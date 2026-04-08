import json
import sys
from collections import Counter
from pathlib import Path


ARTWORKS = {
    "泼水节": (
        "傣族 节庆 龙舟 水岸 女性 背影 长裙 阳伞 高发髻 "
        "蛋壳镶嵌 螺钿 银箔罩漆研磨 泥银彩绘 华丽 端庄 唐风 "
        "前景竖向人物 后景横向水面 疏密对比 静中有动"
    ),
    "梳妆傣女": (
        "傣族 女性 单体人物 竖幅 梳妆 修长 曲线 高发髻 长发 "
        "装饰性 平面化 静态 古典意味 漆艺肌理"
    ),
    "织毛衣的傣女": (
        "傣族 女性 日常生活 劳动姿态 修长 朴素 温润 "
        "装饰性 平面构成 节奏感 漆面光泽"
    ),
}


CANDIDATES = {
    "theme": [
        "傣族",
        "节庆",
        "女性",
        "龙舟",
        "水岸",
        "梳妆",
        "劳动",
        "日常生活",
    ],
    "form": [
        "背影",
        "长裙",
        "阳伞",
        "高发髻",
        "修长",
        "竖幅",
        "平面化",
        "疏密对比",
        "静中有动",
        "节奏感",
    ],
    "material": [
        "蛋壳镶嵌",
        "螺钿",
        "银箔罩漆研磨",
        "泥银彩绘",
        "漆艺肌理",
        "漆面光泽",
    ],
    "mood": [
        "华丽",
        "端庄",
        "唐风",
        "古典意味",
        "温润",
        "装饰性",
        "朴素",
    ],
}


DEFAULT_INPUT = "student_keywords_input.json"
DEFAULT_TEXT_OUTPUT = "generated_art_concept.txt"
DEFAULT_JSON_OUTPUT = "generated_art_prompt.json"
DEFAULT_AVOID_KEYWORDS = ["现代城市高楼", "摄影写实风", "油画笔触", "科幻元素"]


def extract_keywords(artworks, candidates):
    counts = {category: Counter() for category in candidates}
    for text in artworks.values():
        for category, words in candidates.items():
            for word in words:
                if word in text:
                    counts[category][word] += text.count(word)
    return counts


def top_keywords(counts, limit=4):
    return {
        category: [word for word, _ in counter.most_common(limit)]
        for category, counter in counts.items()
    }


def unique_keep_order(items):
    seen = set()
    result = []
    for item in items:
        if item and item not in seen:
            seen.add(item)
            result.append(item)
    return result


def load_student_input(file_path):
    data = json.loads(Path(file_path).read_text(encoding="utf-8"))
    required_top = [
        "student_name",
        "reference_author",
        "reference_works",
        "style_keywords",
        "scene_keywords",
    ]
    for key in required_top:
        if key not in data:
            raise ValueError(f"JSON 缺少顶层字段：{key}")

    required_lists = ["reference_works", "style_keywords", "scene_keywords"]
    for key in required_lists:
        if not isinstance(data[key], list):
            raise ValueError(f"{key} 必须是数组列表")

    if "avoid_keywords" in data and not isinstance(data["avoid_keywords"], list):
        raise ValueError("avoid_keywords 必须是数组列表")

    if "avoid_keywords" not in data:
        data["avoid_keywords"] = DEFAULT_AVOID_KEYWORDS.copy()

    return data


def classify_student_style_keywords(style_keywords):
    classified = {category: [] for category in CANDIDATES}
    extras = []
    for keyword in style_keywords:
        matched = False
        for category, words in CANDIDATES.items():
            if keyword in words:
                classified[category].append(keyword)
                matched = True
        if not matched:
            extras.append(keyword)
    return classified, extras


def merge_with_style(student_input, style_selected):
    classified, extras = classify_student_style_keywords(student_input["style_keywords"])
    return {
        "theme": unique_keep_order(classified["theme"] + style_selected["theme"])[:6],
        "form": unique_keep_order(classified["form"] + style_selected["form"])[:6],
        "material": unique_keep_order(classified["material"] + style_selected["material"])[:6],
        "mood": unique_keep_order(classified["mood"] + style_selected["mood"])[:6],
        "scene": unique_keep_order(student_input["scene_keywords"])[:5],
        "avoid": unique_keep_order(student_input["avoid_keywords"])[:6],
        "extra_style": extras[:6],
    }


def build_title(student_input):
    hint = student_input.get("title_hint", "").strip()
    if hint:
        return hint
    return "月下澜沧新歌"


def build_prompt(student_input, merged):
    theme = "、".join(merged["theme"])
    form = "、".join(merged["form"])
    material = "、".join(merged["material"])
    mood = "、".join(merged["mood"])
    scene = "、".join(merged["scene"])
    avoid = "、".join(merged["avoid"])
    works = "、".join(student_input["reference_works"])
    extra_style = "、".join(merged["extra_style"])

    extra_sentence = ""
    if extra_style:
        extra_sentence = f"另外请吸收以下补充风格词：{extra_style}。"

    return (
        "本次生成的首要目标，是检验学生是否真正理解了原作者及其画风。"
        f"请参考{student_input['reference_author']}在《{works}》中体现出的装饰性平面构成经验，"
        "创作一幅具有现代中国漆画气质的新作品。"
        f"主题关键词为：{theme}；"
        f"场景关键词为：{scene}；"
        f"造型关键词为：{form}；"
        f"材料与工艺关键词为：{material}；"
        f"整体气质关键词为：{mood}。"
        f"{extra_sentence}"
        "请注意，学生个人想法只能作为轻微补充，首要任务仍然是体现对原作者风格经验的吸收与融合，而不是机械复制具体画面，也不是偏离原作者语言体系自由发挥。"
        "画面应强调平面装饰感、东方审美、漆层光泽、细腻肌理与节奏化构图。"
        f"请避免出现以下元素：{avoid}。"
        "最终输出应是一幅首先能看出乔十光傣族题材漆画语言来源、其次才带有少量学生个人理解的新方案图像。"
    )


def build_statement(student_input, merged, style_selected):
    return {
        "student_name": student_input["student_name"],
        "reference_author": student_input["reference_author"],
        "reference_works": student_input["reference_works"],
        "new_title": build_title(student_input),
        "student_input": student_input,
        "author_style_keywords": style_selected,
        "merged_keywords": merged,
        "creative_prompt": build_prompt(student_input, merged),
    }


def write_outputs(result, text_output, json_output):
    with open(text_output, "w", encoding="utf-8") as f:
        f.write("新作品名称：" + result["new_title"] + "\n\n")
        f.write("参考作者：" + result["reference_author"] + "\n")
        f.write("参考作品：" + "、".join(result["reference_works"]) + "\n\n")
        f.write("融合后主题关键词：" + "、".join(result["merged_keywords"]["theme"]) + "\n")
        f.write("融合后场景关键词：" + "、".join(result["merged_keywords"]["scene"]) + "\n")
        f.write("融合后造型关键词：" + "、".join(result["merged_keywords"]["form"]) + "\n")
        f.write("融合后材料关键词：" + "、".join(result["merged_keywords"]["material"]) + "\n")
        f.write("融合后气质关键词：" + "、".join(result["merged_keywords"]["mood"]) + "\n")
        if result["merged_keywords"]["extra_style"]:
            f.write("补充风格词：" + "、".join(result["merged_keywords"]["extra_style"]) + "\n")
        f.write("避免元素：" + "、".join(result["merged_keywords"]["avoid"]) + "\n\n")
        f.write("创作提示词：\n" + result["creative_prompt"] + "\n")

    with open(json_output, "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=2)


def main():
    input_path = sys.argv[1] if len(sys.argv) > 1 else DEFAULT_INPUT

    counts = extract_keywords(ARTWORKS, CANDIDATES)
    style_selected = top_keywords(counts)
    student_input = load_student_input(input_path)
    merged = merge_with_style(student_input, style_selected)
    result = build_statement(student_input, merged, style_selected)

    write_outputs(result, DEFAULT_TEXT_OUTPUT, DEFAULT_JSON_OUTPUT)
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
