# 模型接入与脚本调用

## 配置优先级

图片脚本按以下顺序读取配置:

1. 环境变量: `IMAGE_BASE_URL`、`IMAGE_API_KEY`、`IMAGE_MODEL`
2. OpenAI 兼容变量: `OPENAI_BASE_URL`、`OPENAI_API_KEY`、`IMAGE_MODEL`
3. `scripts/config.local`
4. `scripts/config`
5. 默认值: `base_url=https://api.openai.com/v1`, `model=gpt-image-2`

不要把真实密钥写进 `SKILL.md` 或参考文件。需要本地文件配置时,复制 `scripts/config.example` 为 `scripts/config.local`。

## 运行依赖

运行环境需要:

- `python3`
- Python 包: `httpx`、`Pillow`

缺依赖时先安装依赖,不要改脚本逻辑:

```bash
python3 -m pip install httpx pillow
```

## 默认模型配置

默认使用 `gpt-image-2`。如果要显式配置,使用:

```bash
export IMAGE_API_KEY="你的密钥"
export IMAGE_BASE_URL="https://api.openai.com/v1"
export IMAGE_MODEL="gpt-image-2"
```

如果使用第三方 OpenAI 兼容网关,把 `IMAGE_BASE_URL` 改成对应地址。

## 单张生图

文生图:

```bash
python3 <技能目录>/scripts/generate_image.py \
  --prompt "<提示词>" \
  --output "<输出目录>/raw/01.png" \
  --size "1024x1536"
```

图生图:

```bash
python3 <技能目录>/scripts/generate_image.py \
  --prompt "<提示词>" \
  --image "<参考图>" \
  --output "<输出目录>/raw/01.png" \
  --size "1024x1536"
```

## 批量生图

优先使用 `scripts/batch_generate.py`:

```bash
python3 <技能目录>/scripts/batch_generate.py \
  --batch "<输出目录>/tasks.json" \
  --workers 2 \
  --result "<输出目录>/batch_result.json"
```

## 生成后压缩

压缩不调用图片接口,不需要 API Key。只有用户明确要求压缩、转格式或发布包时才执行:

```bash
python3 <技能目录>/scripts/compress_image.py \
  "<输出目录>/raw" \
  --output "<输出目录>/compressed" \
  --format webp \
  --quality 80
```

如果要递归处理子目录,增加 `--recursive`。如果要输出机器可读结果,增加 `--json`。

## 任务文件字段

每项必须有:

- `output`: 输出图片路径,可写绝对路径或相对 `tasks.json` 所在目录的路径
- `prompt` 或 `prompt_file`: 二选一

可选字段:

- `size`: 默认 `1024x1536`
- `ref`: 参考图路径; 存在时走图生图
- `negative_prompt`: 会追加到提示词末尾,因为多数 OpenAI 兼容图片接口不支持单独的负向参数

## 失败处理

- 未配置 API 密钥: 停止并要求用户设置环境变量或 `scripts/config.local`
- API 返回 200 但没有图片数据: 视为失败,记录响应前 1000 字符
- 参考图不存在: 直接失败,不要自动改成文生图
- 批量任务中一张失败: 在 `batch_result.json` 记录失败项,不要伪造成功产物
- 模型名不可用: 报告接口返回的真实错误,不要自行换模型
- 压缩失败: 报告 `compress_image.py` 的真实错误,不要删除或覆盖原图
