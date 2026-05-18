# Image Generator Skill

![Image Generator Skill overview](assets/skill-overview.webp)

这是一个面向中文用户的通用图片生成 Skill。它把“用户需求 -> 风格判断 -> 提示词 -> 生图脚本 -> 批量任务 -> 可选压缩”整理成一套可复用流程,适合接入 Codex、OpenClaw 或其他能读取 `SKILL.md` 的 agent。

它不是单纯写一句 prompt 的生图模板,而是一个带脚本、参考风格库和后处理能力的完整工作流。

## 核心能力

- 文生图: 根据文字需求生成封面、海报、知识卡、产品图、教程图等。
- 图生图: 使用参考图保留主体、构图、风格或氛围。
- 批量生图: 用 `tasks.json` 管理多张图和风格一致性。
- 小红书风格: 内置画幅、安全区、版式密度、字体层级、装饰策略和风格预设。
- 生成后压缩: 用户明确要求时,用内置脚本输出 WebP/JPEG/PNG 轻量图。
- 中文可用: 文档、CLI 帮助和错误提示都面向中文用户。

## 目录结构

```text
image-generator/
  SKILL.md
  agents/openai.yaml
  assets/
    skill-overview.webp
  references/
    general-styles.md
    xiaohongshu-styles.md
    reference-images.md
    prompt-template.md
    model-integration.md
    post-processing.md
    task-recipes.md
    style-director.md
  scripts/
    generate_image.py
    batch_generate.py
    compress_image.py
    config.example
  requirements.txt
```

## 安装依赖

```bash
python3 -m pip install -r requirements.txt
```

## 配置密钥

推荐用环境变量:

```bash
export IMAGE_API_KEY="你的密钥"
export IMAGE_BASE_URL="https://api.openai.com/v1"
export IMAGE_MODEL="gpt-image-2"
```

也可以复制配置模板:

```bash
cp scripts/config.example scripts/config.local
```

然后在 `scripts/config.local` 写入自己的 `api_key`。不要把 `scripts/config.local` 提交到 GitHub。

## 单张生图

```bash
python3 scripts/generate_image.py \
  --prompt "一张小红书风格的英语学习卡片,水彩手绘,奶油底色,标题为「每天 5 分钟背单词」" \
  --output ./image-output/raw/01.png \
  --size "1024x1536"
```

## 参考图生图

```bash
python3 scripts/generate_image.py \
  --prompt "参考图片的构图和温柔手绘质感,改成小红书英语学习知识卡,保留留白和纸张纹理" \
  --image ./reference.png \
  --output ./image-output/raw/01.png \
  --size "1024x1536"
```

## 批量生图

创建 `tasks.json`:

```json
[
  {
    "prompt": "小红书封面图,主题是英语自然拼读,水彩手绘,奶油底色,标题为「自然拼读入门」",
    "output": "raw/01.png",
    "size": "1024x1536"
  },
  {
    "prompt": "同一风格的知识卡,展示 3 个短元音例子,手账便签排版",
    "output": "raw/02.png",
    "ref": "raw/01.png",
    "size": "1024x1536"
  }
]
```

执行:

```bash
python3 scripts/batch_generate.py \
  --batch ./image-output/tasks.json \
  --workers 2 \
  --result ./image-output/batch_result.json
```

## 按需压缩

压缩默认不会自动执行。只有用户明确要求“压缩、发布包、上传前处理、转 WebP/JPEG/PNG”时才使用:

```bash
python3 scripts/compress_image.py \
  ./image-output/raw \
  --output ./image-output/compressed \
  --format webp \
  --quality 80
```

递归压缩:

```bash
python3 scripts/compress_image.py \
  ./image-output/raw \
  --output ./image-output/compressed \
  --format webp \
  --quality 85 \
  --recursive
```

输出 JSON:

```bash
python3 scripts/compress_image.py ./image-output/raw --output ./image-output/compressed --json
```

## 接入 agent 的使用方式

把本目录作为一个 skill 提供给 agent,让 agent 读取 `SKILL.md`。当用户要求生成图片时,agent 会按需读取 `references/` 中的风格和脚本说明,再执行 `scripts/` 中的确定性脚本。

推荐用户这样描述需求:

```text
使用 image-generator 生成一张小红书英语学习封面。
主题: 自然拼读入门
风格: 水彩手绘,奶油底色,手账贴纸
尺寸: 1024x1536
要求: 生成后再压缩成 WebP 发布图
```

## 比普通生图 Skill 强在哪里

普通生图 skill 往往只做一件事: 把一句需求转成一张图。这个 skill 多了几层工程化能力:

| 能力 | 普通生图 Skill | Image Generator Skill |
| --- | --- | --- |
| 执行方式 | 依赖模型临场发挥 | 固定脚本入口,可复现、可排错 |
| 风格控制 | 一句 prompt 描述 | `references/` 拆分通用风格、小红书风格、参考图策略 |
| 小红书适配 | 常见只写“小红书风” | 明确画幅、安全区、字体层级、版式密度、装饰策略 |
| 批量一致性 | 多张图容易跑偏 | `tasks.json` + `ref` 支持风格锚点 |
| 产物管理 | 只有最终图片 | `brief.md`、`style-plan.md`、`prompts/`、`batch_result.json`、`raw/` |
| 后处理 | 通常没有 | 内置压缩脚本,按需输出 `compressed/` |
| 中文使用 | 容易混英文说明 | 文档、命令帮助、错误提示都已中文化 |
| 安全边界 | 容易把密钥写进说明 | `config.example` 留空密钥,`.gitignore` 忽略本地配置 |

## 适合场景

- 小红书封面、知识卡、教程卡、种草图。
- 教育类图片、英语学习卡、亲子学习图。
- 产品教程图、工具功能说明图。
- 需要统一风格的一组图片。
- 需要生成原图后再压缩成发布图的流程。

## 注意事项

- 默认模型是 `gpt-image-2`。
- `scripts/config.local`、`scripts/config`、生成结果和压缩结果默认不提交。
- 压缩不需要 API Key,也不会调用生图接口。
- 图片内中文建议保持短标题和关键词,长说明放到外部文案。
