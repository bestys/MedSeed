import asyncio

from app.services import translator


def test_qxs_prompt_forbids_hanyu_pinyin_and_wylie():
    prompt = translator.build_translation_prompt("感冒药怎么吃", "按说明书服用。", "qxs")
    assert "汉语拼音" in prompt
    assert "藏文" in prompt
    assert "羌语拼音" in prompt
    assert "Gěngmào" in prompt


def test_qxs_rejects_toned_hanyu_pinyin():
    error = translator.translation_quality_error(
        "qxs",
        "感冒药怎么吃",
        "按说明书服用",
        "Gěngmào yào zěnme chī",
        "Tūngdǔ gěngmào duō wèi bìngdú gǎnrǎn, tuìrè yào xū àn shuōmíngshū jìliàng fúyòng.",
    )
    assert error


def test_qxs_rejects_numbered_pinyin_and_wylie():
    assert translator.translation_quality_error("qxs", "随便", "随便", "Ganmao yao", "Sui1bian4")
    assert translator.translation_quality_error(
        "qxs",
        "高血压用药指南",
        "按时服药",
        "Khrag-shed mtho smen thuq lam",
        "Khrag-shed smen nyin-ltar dus-tshod gcig tu thuq.",
    )


def test_qxs_rejects_leftover_chinese_instructions():
    error = translator.translation_quality_error(
        "qxs",
        "感冒药怎么吃",
        "退热药需按说明书剂量服用，儿童不可随意用成人剂型。",
        "Ganmao yao zem qha",
        "tui-re yao qha le说明书dose qhingggai, tshuax-mi jo qha ma xu 成人剂型.",
    )
    assert error


def test_bo_and_ii_require_their_scripts():
    assert translator.translation_quality_error("bo", "阿司匹林", "随餐服用", "Aspirin", "Take with food")
    assert translator.translation_quality_error("bo", "阿司匹林", "随餐服用", "ཨ་སི་པི་རིན", "ཟས་དང་མཉམ་དུ་འཐུང་།") is None
    assert translator.translation_quality_error("ii", "儿童用药", "按体重选择剂型", "Children", "Use the child dose")
    assert translator.translation_quality_error("ii", "儿童用药", "按体重选择剂型", "ꆈꌠ", "ꆈꌠꉙ ꀉꑳ") is None


def test_qxs_accepts_qiang_orthography():
    error = translator.translation_quality_error(
        "qxs",
        "感冒药怎么吃",
        "按说明书剂量服用，儿童不可用成人剂型。",
        "Ganmao jo qha ddeu",
        "Ganmao du we bingdu. Tuire jo xu shuomingshu qha. Tshuax-mi daren jo qha ma xu.",
    )
    assert error is None


def test_translate_qxs_retries_after_pinyin(monkeypatch):
    monkeypatch.setattr(translator.settings, "translation_mode", "siliconflow")
    monkeypatch.setattr(translator.settings, "siliconflow_api_key", "test-key")

    calls = {"n": 0}

    class FakeResponse:
        def __init__(self, content):
            self.status_code = 200
            self._content = content
            self.text = content

        def json(self):
            return {"choices": [{"message": {"content": self._content}}]}

    class FakeClient:
        def __init__(self, *args, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return False

        async def post(self, *args, **kwargs):
            calls["n"] += 1
            if calls["n"] == 1:
                return FakeResponse(
                    '{"title":"Gěngmào yào zěnme chī","body":"Tūngdǔ gěngmào yào fúyòng."}'
                )
            return FakeResponse(
                '{"title":"Ganmao jo qha ddeu","body":"Ganmao du we bingdu. Tshuax-mi daren jo qha ma xu."}'
            )

    monkeypatch.setattr(translator.httpx, "AsyncClient", FakeClient)
    title, body = asyncio.run(translator.translate_article("感冒药怎么吃", "按说明书服用。", "qxs"))
    assert calls["n"] == 2
    assert "Gěngmào" not in title
    assert "qha" in body
