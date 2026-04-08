import argparse
import base64
import json
import os
from pathlib import Path

import requests

from generate_lacquer_prompt import (
    ARTWORKS,
    CANDIDATES,
    DEFAULT_INPUT,
    build_statement,
    extract_keywords,
    load_student_input,
    merge_with_style,
    top_keywords,
    write_outputs,
)


DEFAULT_BASE_URL = os.environ.get("ARK_BASE_URL", "https://ark.cn-beijing.volces.com/api/v3")
DEFAULT_MODEL = os.environ.get("ARK_IMAGE_MODEL", "seedream-5-0-lite")
DEFAULT_SIZE = "1024x1024"
DEFAULT_QUALITY = "high"
DEFAULT_FILE_EXTENSION = "jpeg"
OUTPUT_DIR = Path("generated_images")


def ensure_api_key():
    api_key = os.environ.get("ARK_API_KEY")
    if not api_key:
        raise RuntimeError(
            "未检测到 ARK_API_KEY。请先在当前 PowerShell 会话中执行："
            "$env:ARK_API_KEY='你的火山方舟API Key'"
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
    target_path.write_bytes(base64.b64decode(image_b64))


def save_image_from_url(image_url, target_path):
    response = requests.get(image_url, timeout=180)
    response.raise_for_status()
    target_path.write_bytes(response.content)


def extract_error_text(response):
    try:
        payload = response.json()
        return json.dumps(payload, ensure_ascii=False, indent=2)
    except Exception:
        return response.text


def send_generation_request(api_url, api_key, payload):
    return requests.post(
        api_url,
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        },
        json=payload,
        timeout=180,
    )


def generate_image(result, *, base_url, model, size, quality):
    api_key = ensure_api_key()
    api_url = base_url.rstrip("/") + "/images/generations"
    payload = {
        "model": model,
        "prompt": result["creative_prompt"],
        "size": size,
        "quality": quality,
    }
    response = send_generation_request(api_url, api_key, payload)

    # Some Seedream variants reject quality/size style parameters.
    if response.status_code >= 400:
        error_text = extract_error_text(response)
        if "parameter `quality` is not supported" in error_text:
            payload.pop("quality", None)
            response = send_generation_request(api_url, api_key, payload)
        if response.status_code >= 400:
            error_text = extract_error_text(response)
            if "parameter `size` is not supported" in error_text:
                payload.pop("size", None)
                response = send_generation_request(api_url, api_key, payload)

    if response.status_code >= 400:
        raise RuntimeError(
            "Seedream 图像接口调用失败。\n"
            f"请求地址：{api_url}\n"
            f"模型：{model}\n"
            f"最终请求参数：{json.dumps(payload, ensure_ascii=False)}\n"
            f"状态码：{response.status_code}\n"
            f"响应内容：\n{extract_error_text(response)}"
        )

    data = response.json()
    if not data.get("data"):
        raise RuntimeError("接口已调用成功，但没有返回图片数据。")

    OUTPUT_DIR.mkdir(exist_ok=True)
    image_item = data["data"][0]
    image_b64 = image_item.get("b64_json")
    image_url = image_item.get("url")

    if image_b64:
        image_path = OUTPUT_DIR / f"{sanitize_filename(result['new_title'])}.png"
        save_image_from_b64(image_b64, image_path)
        return image_path

    if image_url:
        image_path = OUTPUT_DIR / f"{sanitize_filename(result['new_title'])}.{DEFAULT_FILE_EXTENSION}"
        save_image_from_url(image_url, image_path)
        return image_path

    raise RuntimeError(
        "接口已调用成功，但返回结果中既没有 b64_json，也没有 url，无法保存图片。\n"
        f"原始响应：{json.dumps(data, ensure_ascii=False, indent=2)}"
    )


def main():
    parser = argparse.ArgumentParser(description="根据学生JSON输入自动调用火山方舟 Seedream 自主生图")
    parser.add_argument("input_json", nargs="?", default=DEFAULT_INPUT, help="学生关键词 JSON 文件路径")
    parser.add_argument(
        "--base-url",
        default=DEFAULT_BASE_URL,
        help="火山方舟基础地址，例如 https://ark.cn-beijing.volces.com/api/v3",
    )
    parser.add_argument(
        "--model",
        default=DEFAULT_MODEL,
        help="Seedream 模型ID或推理接入点名称，建议优先使用你控制台里实际可调用的值",
    )
    parser.add_argument("--size", default=DEFAULT_SIZE, help="图片尺寸，例如 1024x1024")
    parser.add_argument("--quality", default=DEFAULT_QUALITY, help="图片质量，例如 low/medium/high")
    args = parser.parse_args()

    result = build_result_from_json(args.input_json)
    write_outputs(result, "generated_art_concept.txt", "generated_art_prompt.json")
    image_path = generate_image(
        result,
        base_url=args.base_url,
        model=args.model,
        size=args.size,
        quality=args.quality,
    )

    print("已完成 Seedream 自主生图。")
    print(f"使用模型：{args.model}")
    print(f"生成图片保存在：{image_path.resolve()}")
    print("如果报模型不存在，请把控制台里的真实模型ID或推理接入点名称传给 --model 再重试。")


if __name__ == "__main__":
    main()
