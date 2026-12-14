import json
import re
import time
from dataclasses import dataclass

import httpx

from app.config import settings
from app.models import LOCALES


@dataclass
class TranslationRun:
    title: str
    body: str
    mode: str
    model: str
    duration_ms: int
    retry_count: int

LOCALE_NAMES = {
    "en": "English",
    "bo": "藏语（使用藏文书面语 བོད་ཡིག，不要拉丁转写）",
    "ii": "彝语（使用规范彝文 ꆈꌠꉙ，不要整段留汉字）",
    "qxs": "四川羌语（尔玛语 Rma；茂县、汶川、理县一带，用羌语拼音方案）",
}

STUB_PREFIX = {
    "en": "[EN]",
    "bo": "[BO]",
    "ii": "[II]",
    "qxs": "[QXS]",
}

_PINYIN_TONES = re.compile(
    r"[āáǎàēéěèīíǐìōóǒòūúǔùǖǘǚǜĀÁǍÀĒÉĚÈĪÍǏÌŌÓǑÒŪÚǓÙǕǗǙǛ]"
)
_NUMBERED_PINYIN = re.compile(r"(?:[a-züÜ]+[1-5]){2,}", re.I)
_TIBETAN_SCRIPT = re.compile(r"[\u0F00-\u0FFF]")
_YI_SCRIPT = re.compile(r"[\uA000-\uA48F]")
_WYLIE_TOKENS = {
    "khrag",
    "khrag-shed",
    "byis",
    "byis-pa",
    "rgyu",
    "rgyu-mai",
    "smen",
    "ltar",
    "nyin-ltar",
    "thabs",
    "bcad",
    "dgos",
    "gcig",
    "brjed",
    "tshad",
    "gnyis",
    "mtho",
    "spyod",
    "spyod-thabs",
    "bde-jags",
    "ji-ltar",
    "dus-tshod",
    "bcag",
    "ril-bu",
}
_LEFTOVER_ZH = (
    "说明书",
    "剂量",
    "服用",
    "儿童",
    "成人",
    "剂型",
    "病毒",
    "感染",
    "普通感冒",
    "退热",
    "按时",
    "随便",
    "怎么吃",
    "饭前",
    "饭后",
    "用药指南",
    "不可随意",
    "退热药",
)

_PINYIN_FUNCTION_WORDS = {
    "zenme",
    "zenmeyang",
    "weishenme",
    "haishi",
    "huozhe",
    "buneng",
    "bukeyi",
    "keyi",
    "suiyi",
    "suiji",
    "fuyong",
    "jiliang",
    "shuomingshu",
    "chengren",
    "ertong",
    "ernv",
    "putong",
    "duowei",
    "ganran",
    "bingdu",
    "tuire",
    "ganmao",
    "weiyao",
    "nihao",
    "ninhao",
    "fanqian",
    "fanhou",
    "jixing",
    "zhongyao",
    "zenmechi",
    "yao",
    "chi",
}

_QXS_GUIDE = """
这是四川羌语（自称尔玛 Rma），不是藏语，不是彝语，更不是汉语拼音。
书写必须用羌语拼音方案（拉丁字母，可出现 bb/dd/gg、qh/gh/hh、ng、xse、njaq、tshuax 等）。
严禁：
- 把中文改写成汉语拼音。错误示例：Gěngmào yào zěnme chī、Weiyao fan qian chi、Sui1bian4。
- 输出汉语拼音声调符（ā á ǎ à）或数字声调（yao4）。
- 输出藏文或藏文 Wylie。错误示例：khrag-shed、byis-pa、smen thuq lam。
- 输出彝文或整段中文。
药品商品名/通用名可保留中文或英文；说明书、剂量、儿童、成人剂型等说明语必须译成羌语，禁止夹杂汉字。
风格提示：Nga qha le.（我吃了） / Tshuax-mi jo qha ma xu.（不要让小孩吃药）
""".strip()


def build_translation_prompt(title: str, body: str, locale: str, extra: str | None = None) -> str:
    language = LOCALE_NAMES[locale]
    parts = [
        f"将下列面向四川民族地区的药学科普文章翻译成{language}。",
        "保留医学专有名词，不要添加解释，不要写译者注。",
    ]
    if locale == "qxs":
        parts.append(_QXS_GUIDE)
    elif locale == "bo":
        parts.append("必须使用藏文字母，禁止拉丁转写和汉语拼音。")
    elif locale == "ii":
        parts.append("必须使用规范彝文，禁止只用汉字或拼音代替。")
    parts.append('只输出 JSON：{"title":"...","body":"..."}。')
    if extra:
        parts.append(extra)
    parts.append(f"标题：{title}\n\n正文：{body}")
    return "\n".join(parts)


def translation_quality_error(
    locale: str,
    source_title: str,
    source_body: str,
    title: str,
    body: str,
) -> str | None:
    text = f"{title}\n{body}".strip()
    if not text:
        return "译文缺少标题或正文"
    if locale == "bo":
        if not _TIBETAN_SCRIPT.search(text):
            return "藏语译文必须使用藏文"
        return None
    if locale == "ii":
        if not _YI_SCRIPT.search(text):
            return "彝语译文必须使用规范彝文"
        return None
    if locale != "qxs":
        return None
    if _PINYIN_TONES.search(text):
        return "羌语译文不能使用汉语拼音声调"
    compact = re.sub(r"\s+", "", text)
    if _NUMBERED_PINYIN.search(compact):
        return "羌语译文不能使用数字声调汉语拼音"
    if _TIBETAN_SCRIPT.search(text) or _YI_SCRIPT.search(text):
        return "羌语译文不能使用藏文或彝文"
    leftover = [phrase for phrase in _LEFTOVER_ZH if phrase in text]
    if leftover:
        return "羌语译文残留了中文说明语，请译成羌语拼音"
    tokens = re.findall(r"[a-z]+(?:-[a-z]+)?", text.lower())
    if tokens:
        wylie_hits = sum(1 for token in tokens if token in _WYLIE_TOKENS)
        if wylie_hits >= 2:
            return "羌语译文疑似藏文转写，请用羌语拼音方案重译"
        pinyin_hits = sum(1 for token in tokens if token in _PINYIN_FUNCTION_WORDS)
        qiang_markers = sum(
            1
            for token in tokens
            if token.startswith(("bb", "dd", "gg", "qh", "tshuax", "njaq", "xse"))
            or token in {"nga", "qha", "ddeu", "jo", "gguax"}
        )
        if pinyin_hits >= 3 and qiang_markers == 0:
            return "羌语译文疑似汉语拼音，请用羌语拼音方案重译"
        if pinyin_hits / max(len(tokens), 1) >= 0.45 and qiang_markers == 0:
            return "羌语译文疑似汉语拼音，请用羌语拼音方案重译"
    source = f"{source_title}{source_body}"
    han = len(re.findall(r"[\u4e00-\u9fff]", text))
    source_han = len(re.findall(r"[\u4e00-\u9fff]", source))
    latin = len(re.findall(r"[A-Za-z]", text))
    if source_han >= 8 and han > 12 and han > latin:
        return "羌语译文不能整段保留中文"
    return None


def _extract_json(text: str) -> dict:
    text = (text or "").strip()
    decoder = json.JSONDecoder()
    last_error = "模型未返回 JSON"
    for index, char in enumerate(text):
        if char != "{":
            continue
        try:
            data, _ = decoder.raw_decode(text[index:])
        except json.JSONDecodeError as exc:
            last_error = str(exc)
            continue
        if isinstance(data, dict):
            title = str(data.get("title") or "").strip()
            body = str(data.get("body") or "").strip()
            if title and body:
                return {"title": title, "body": body}
    raise ValueError(last_error)


def _system_prompt(locale: str) -> str:
    if locale == "qxs":
        return (
            "You are a Qiang (Rma) medical translator for Sichuan Ngawa. "
            "Write Qiang practical orthography, never Hanyu Pinyin or Tibetan. Reply with JSON only."
        )
    return "You are a professional medical translator for Sichuan ethnic regions. Reply with JSON only."


async def run_translation(title: str, body: str, locale: str) -> TranslationRun:
    if locale not in LOCALES:
        raise ValueError("不支持的语言")

    started = time.perf_counter()
    mode = (settings.translation_mode or "stub").lower()
    model = "stub" if mode == "stub" else settings.siliconflow_model
    retry_count = 0
    if mode == "stub":
        prefix = STUB_PREFIX[locale]
        return TranslationRun(
            title=f"{prefix} {title}",
            body=f"{prefix}\n{body}",
            mode="stub",
            model="stub",
            duration_ms=int((time.perf_counter() - started) * 1000),
            retry_count=0,
        )
    if not (settings.siliconflow_api_key or "").strip():
        raise ValueError("未配置翻译服务，无法生成译文")

    headers = {
        "Authorization": f"Bearer {settings.siliconflow_api_key}",
        "Content-Type": "application/json",
    }
    last_error = None
    extra = None
    async with httpx.AsyncClient(timeout=180) as client:
        for attempt in range(2):
            if attempt:
                retry_count += 1
            payload = {
                "model": settings.siliconflow_model,
                "messages": [
                    {"role": "system", "content": _system_prompt(locale)},
                    {
                        "role": "user",
                        "content": build_translation_prompt(title, body, locale, extra),
                    },
                ],
                "temperature": 0.2 if attempt == 0 else 0.35,
                "max_tokens": 4096,
                "response_format": {"type": "json_object"},
            }
            try:
                response = await client.post(
                    f"{settings.siliconflow_base_url.rstrip('/')}/chat/completions",
                    headers=headers,
                    json=payload,
                )
            except httpx.TimeoutException:
                last_error = "翻译接口超时"
                extra = "上次请求超时，请只输出 JSON 译文。"
                continue
            if response.status_code >= 400:
                raise ValueError(f"翻译接口 {response.status_code}: {response.text[:300]}")
            content = response.json()["choices"][0]["message"]["content"]
            try:
                data = _extract_json(content)
            except ValueError as exc:
                last_error = str(exc)
                extra = "上次没有返回合法 JSON，请只输出 {\"title\":\"...\",\"body\":\"...\"}。"
                continue
            translated_title = (data.get("title") or "").strip()
            translated_body = (data.get("body") or "").strip()
            if not translated_title or not translated_body:
                last_error = "译文缺少标题或正文"
                extra = "上次译文缺少 title 或 body，请完整翻译。"
                continue
            quality_error = translation_quality_error(
                locale, title, body, translated_title, translated_body
            )
            if quality_error:
                last_error = quality_error
                extra = f"上次结果不合格：{quality_error}。请按要求重译，不要输出汉语拼音或藏文转写。"
                continue
            return TranslationRun(
                title=translated_title,
                body=translated_body,
                mode=mode,
                model=model,
                duration_ms=int((time.perf_counter() - started) * 1000),
                retry_count=retry_count,
            )
    raise ValueError(last_error or "翻译失败")


async def translate_article(title: str, body: str, locale: str) -> tuple[str, str]:
    run = await run_translation(title, body, locale)
    return run.title, run.body
