import argparse
import base64
import os
from pathlib import Path

import requests

from generate_lacquer_prompt import (
    DEFAULT_INPUT,
    build_statement,
    extract_keywords,
    load_student_input,
    merge_with_style,
    top_keywords,
    write_outputs,
    ARTWORKS,
    CANDIDATES,
)


DEFAULT_MODEL = "gpt-image-1"
DEFAULT_SIZE = "1024x1024"
DEFAULT_QUALITY = "high"
DEFAULT_OUTPUT_FORMAT = "png"
OUTPUT_DIR = Path("generated_images")


def ensure_api_key():
    api_key = os.environ.get("OPENAI_API_KEY")
    if not api_key:
        raise RuntimeError(
            "未检测到 OPENAI_API_KEY。请先在系统环境变量中设置它，"
            "或者在当前 PowerShell 会话中执行：$env:OPENAI_API_KEY='你的Key'"
        )
    return api_key


def build_result_from_json(input_path):
    counts = extract_keywords(ARTWORKS, CANDIDATES)
    style_selected = top_keywords(counts)
    student_input = load_student_input(input_path)
    merged = merge_with_style(student_input, style_selected)
    return build_statement(student_input, merged, style_selected)


def sanitize_filename(name):
    invalid = '<>:"/\\|?*'
    for ch in invalid:
        name = name.replace(ch, "_")
    return name.strip() or "generated_image"


def save_image_from_b64(image_b64, target_path):
    image_bytes = base64.b64decode(image_b64)
    target_path.write_bytes(image_bytes)


def generate_image(result, model, size, quality):
    api_key = ensure_api_key()
    response = requests.post(
        "https://api.openai.com/v1/images/generations",
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        },
        json={
            "model": model,
            "prompt": result["creative_prompt"],
            "size": size,
            "quality": quality,
            "output_format": DEFAULT_OUTPUT_FORMAT,
        },
        timeout=180,
    )

    if response.status_code >= 400:
        raise RuntimeError(f"图像接口调用失败：{response.status_code}\n{response.text}")

    data = response.json()
    if not data.get("data"):
        raise RuntimeError("接口已调用成功，但没有返回图片数据。")

    image_item = data["data"][0]
    image_b64 = image_item.get("b64_json")
    if not image_b64:
        raise RuntimeError("当前响应中没有 b64_json 图像内容，无法保存图片。")

    OUTPUT_DIR.mkdir(exist_ok=True)
    image_path = OUTPUT_DIR / f"{sanitize_filename(result['new_title'])}.png"
    save_image_from_b64(image_b64, image_path)
    return image_path


def main():
    parser = argparse.ArgumentParser(description="根据学生JSON输入自动生成提示词并调用OpenAI自主生图")
    parser.add_argument("input_json", nargs="?", default=DEFAULT_INPUT, help="学生关键词 JSON 文件路径")
    parser.add_argument("--model", default=DEFAULT_MODEL, help="OpenAI 图像模型名称")
    parser.add_argument("--size", default=DEFAULT_SIZE, help="图片尺寸，例如 1024x1024")
    parser.add_argument("--quality", default=DEFAULT_QUALITY, help="图片质量，例如 low/medium/high")
    args = parser.parse_args()

    result = build_result_from_json(args.input_json)
    write_outputs(result, "generated_art_concept.txt", "generated_art_prompt.json")
    image_path = generate_image(result, args.model, args.size, args.quality)

    print("已完成自主生图。")
    print(f"生成图片保存在：{image_path.resolve()}")
    print("你也可以把同一份提示词继续拿去其他生图平台对比效果。")


if __name__ == "__main__":
    main()
