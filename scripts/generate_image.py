"""
图片生成器技能的统一生图客户端。

本模块封装 OpenAI 兼容图片接口:
- 文生图: POST /images/generations
- 图生图: POST /images/edits

密钥必须放在技能外部。优先使用环境变量,也可以在脚本旁创建不提交的
scripts/config.local。
"""

from __future__ import annotations

import argparse
import base64
import io
import mimetypes
import os
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

import httpx
from PIL import Image


DEFAULT_BASE_URL = "https://api.openai.com/v1"
DEFAULT_MODEL = "gpt-image-2"
DEFAULT_SIZE = "1024x1536"
DEFAULT_TIMEOUT_SECONDS = 180
CONFIG_CANDIDATES = ("config.local", "config")
ENV_BASE_URL_KEYS = ("IMAGE_BASE_URL", "OPENAI_BASE_URL")
ENV_API_KEY_KEYS = ("IMAGE_API_KEY", "OPENAI_API_KEY")
ENV_MODEL_KEYS = ("IMAGE_MODEL",)


@dataclass(frozen=True)
class ImageRuntimeConfig:
    base_url: str
    api_key: str
    model: str


def load_key_value_config(path: Path) -> dict[str, str]:
    """读取简单的 'key: value' 配置文件。"""
    if not path.exists():
        return {}

    parsed_config: dict[str, str] = {}
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or ":" not in line:
            continue
        key, value = line.split(":", 1)
        parsed_config[key.strip()] = value.split("#", 1)[0].strip()
    return parsed_config


def first_env_value(keys: Iterable[str]) -> str | None:
    for key in keys:
        value = os.getenv(key)
        if value:
            return value
    return None


def find_config_path(explicit_path: str | None = None) -> Path | None:
    if explicit_path:
        candidate = Path(explicit_path).expanduser().resolve()
        assert candidate.exists(), f"config 文件不存在: {candidate}"
        return candidate

    script_dir = Path(__file__).resolve().parent
    for filename in CONFIG_CANDIDATES:
        candidate = script_dir / filename
        if candidate.exists():
            return candidate
    return None


def load_runtime_config(config_path: str | None = None) -> ImageRuntimeConfig:
    selected_config_path = find_config_path(config_path)
    file_config = load_key_value_config(selected_config_path) if selected_config_path else {}

    base_url = first_env_value(ENV_BASE_URL_KEYS) or file_config.get("base_url") or DEFAULT_BASE_URL
    api_key = first_env_value(ENV_API_KEY_KEYS) or file_config.get("api_key")
    model = first_env_value(ENV_MODEL_KEYS) or file_config.get("model") or DEFAULT_MODEL

    assert base_url, "base_url 不能为空"
    assert model, "model 不能为空"
    if not api_key:
        raise RuntimeError(
            "未找到图片 API Key。请设置 IMAGE_API_KEY/OPENAI_API_KEY, "
            "或在 scripts/config.local 中写入 api_key。"
        )

    return ImageRuntimeConfig(base_url=base_url.rstrip("/"), api_key=api_key, model=model)


def save_image_from_base64(base64_data: str, output_path: Path) -> None:
    image_data = base64.b64decode(base64_data)
    image = Image.open(io.BytesIO(image_data))
    image.save(output_path)


def save_image_from_url(client: httpx.Client, image_url: str, output_path: Path) -> None:
    response = client.get(image_url)
    response.raise_for_status()
    image = Image.open(io.BytesIO(response.content))
    image.save(output_path)


def guess_mime_type(path: Path) -> str:
    mime_type, _ = mimetypes.guess_type(path.name)
    return mime_type or "application/octet-stream"


def extract_image_item(response: httpx.Response) -> dict:
    if response.status_code != 200:
        raise RuntimeError(f"图片接口请求失败: HTTP {response.status_code}; body={response.text[:1000]}")

    data = response.json().get("data", [])
    if not data:
        raise RuntimeError(f"图片接口返回成功但没有 data 图片项: body={response.text[:1000]}")

    image_item = data[0]
    if not image_item.get("b64_json") and not image_item.get("url"):
        raise RuntimeError(f"图片接口返回中没有 b64_json 或 url: body={response.text[:1000]}")
    return image_item


def write_image_item(client: httpx.Client, image_item: dict, output_path: Path) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    if image_item.get("b64_json"):
        save_image_from_base64(image_item["b64_json"], output_path)
    else:
        save_image_from_url(client, image_item["url"], output_path)


def generate_image(
    prompt: str,
    output: str | Path,
    size: str = DEFAULT_SIZE,
    images: list[str | Path] | None = None,
    mask: str | Path | None = None,
    config_path: str | None = None,
    verbose: bool = True,
) -> Path:
    """生成图片并返回解析后的输出路径。"""
    prompt_text = prompt.strip()
    assert prompt_text, "prompt 不能为空"
    assert size, "size 不能为空"

    output_path = Path(output).expanduser().resolve()
    runtime_config = load_runtime_config(config_path)
    headers = {"Authorization": f"Bearer {runtime_config.api_key}"}

    if verbose:
        mode = "图生图" if images else "文生图"
        print(f"模式: {mode}")
        print(f"模型: {runtime_config.model}")
        print(f"尺寸: {size}")
        print(f"输出: {output_path}")

    with httpx.Client(
        timeout=DEFAULT_TIMEOUT_SECONDS,
        follow_redirects=True,
        trust_env=False,
    ) as client:
        if images:
            image_paths = [Path(image).expanduser().resolve() for image in images]
            missing_paths = [path for path in image_paths if not path.exists()]
            if missing_paths:
                raise FileNotFoundError(f"输入参考图不存在: {missing_paths[0]}")

            mask_path = Path(mask).expanduser().resolve() if mask else None
            if mask_path and not mask_path.exists():
                raise FileNotFoundError(f"蒙版图片不存在: {mask_path}")

            opened_files = []
            try:
                files = []
                for image_path in image_paths:
                    image_file = image_path.open("rb")
                    opened_files.append(image_file)
                    files.append(("image", (image_path.name, image_file, guess_mime_type(image_path))))

                if mask_path:
                    mask_file = mask_path.open("rb")
                    opened_files.append(mask_file)
                    files.append(("mask", (mask_path.name, mask_file, guess_mime_type(mask_path))))

                response = client.post(
                    f"{runtime_config.base_url}/images/edits",
                    headers=headers,
                    data={"model": runtime_config.model, "prompt": prompt_text, "size": size},
                    files=files,
                )
                image_item = extract_image_item(response)
            finally:
                for opened_file in opened_files:
                    opened_file.close()
        else:
            response = client.post(
                f"{runtime_config.base_url}/images/generations",
                headers={**headers, "Content-Type": "application/json"},
                json={"model": runtime_config.model, "prompt": prompt_text, "size": size},
            )
            image_item = extract_image_item(response)

        write_image_item(client, image_item, output_path)

    if verbose:
        print(f"成功: {output_path} ({output_path.stat().st_size:,} bytes)")
    return output_path


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="通用图片生成脚本")
    parser.add_argument("--prompt", required=True, help="图片提示词")
    parser.add_argument("--output", required=True, help="输出图片路径")
    parser.add_argument("--size", default=os.getenv("IMAGE_SIZE") or DEFAULT_SIZE, help=f"图片尺寸,默认 {DEFAULT_SIZE}")
    parser.add_argument("--image", action="append", default=[], help="参考图片路径; 可重复传入,传入后走图生图")
    parser.add_argument("--mask", help="可选蒙版路径")
    parser.add_argument("--config", help="可选 config.local 路径")
    parser.add_argument("--quiet", action="store_true", help="减少日志输出")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    try:
        generate_image(
            prompt=args.prompt,
            output=args.output,
            size=args.size,
            images=args.image or None,
            mask=args.mask,
            config_path=args.config,
            verbose=not args.quiet,
        )
        return 0
    except Exception as exc:  # noqa: BLE001
        print(f"错误: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
