from datetime import date, datetime, timedelta

from sqlalchemy.orm import Session

from app.deps import hash_password
from app.models import (
    LOCALES,
    ApprovalRecord,
    Article,
    ArticleTranslation,
    DrugAlias,
    LanguageReviewerDefault,
    SearchLog,
    Theme,
    User,
)

LEGACY_REVIEWERS = ("reviewer_ja", "reviewer_ko", "reviewer_ru")
REVIEWER_PROFILES = {
    "en": ("reviewer_en", "Emma Chen"),
    "bo": ("reviewer_bo", "扎西措姆"),
    "ii": ("reviewer_ii", "阿牛木果"),
    "qxs": ("reviewer_qxs", "余雪梅"),
}

SEED_PASSWORD = "Password123"

# 商品名和常见叫法。通用名必须出现在已发布文章里，搜索别名时才能命中。
DRUG_ALIASES = (
    ("阿司匹林", "拜阿司匹灵", "trade"),
    ("阿司匹林", "乙酰水杨酸", "common"),
    ("阿司匹林", "阿司匹林肠溶片", "trade"),
    ("对乙酰氨基酚", "扑热息痛", "common"),
    ("对乙酰氨基酚", "泰诺林", "trade"),
    ("布洛芬", "芬必得", "trade"),
    ("布洛芬", "美林", "trade"),
    ("华法林", "华法令", "common"),
)

ASPIRIN_BODY = """阿司匹林是常用的抗血小板药物，长期服用可能引起恶心、胃痛、胃灼热甚至消化道出血。

预防要点：
1. 尽量随餐或餐后服用，减少对胃黏膜的刺激。
2. 有溃疡病史者应在医师指导下加用胃黏膜保护剂或改用肠溶制剂。
3. 避免同时大量饮酒或联用其他非甾体抗炎药。
4. 出现黑便、呕血或持续胃痛应立即停药并就医。

本内容用于药学科普演示，不能替代执业药师或医师的个性化指导。"""

HYPERTENSION_BODY = """高血压患者需要长期、规律用药，不能按症状自行停药。

正确使用方法：
1. 固定时间服用，漏服后按说明书或药师建议补服，切勿一次吃两倍剂量。
2. 常见药物包括钙通道阻滞剂、ACEI/ARB、利尿剂和β受体阻滞剂，联合方案需由医师确定。
3. 注意头晕、踝部水肿、干咳等不良反应，并监测血压和肾功能。
4. 低盐饮食、规律运动和戒烟可提高降压效果。
5. 甘孜、阿坝等高海拔地区需注意头晕、胸闷，用药方案应结合高原习服情况由医师调整。

本指南面向四川民族地区药学科普平台演示场景。"""

CHILDREN_BODY = """儿童不是缩小版的成人，用药必须按体重、年龄和剂型选择。

注意事项：
1. 优先选择儿童专用剂型，避免自行掰分成人片剂造成剂量不准。
2. 退热药常用对乙酰氨基酚或布洛芬，严格按间隔给药，禁止同时使用两种退热药。
3. 抗生素必须有感染指征，病毒性感冒通常不需要抗生素。
4. 药品放在儿童不能触及的地方，误服立即联系药师或急诊。"""

ASPIRIN_GUIDE_BODY = """阿司匹林用于心脑血管疾病二级预防时，通常每日一次、固定时间服用。

服用建议：
- 肠溶片应整片吞服，不要嚼碎。
- 建议随餐服用以减轻胃肠道不适。
- 手术或拔牙前需告知医师正在服用阿司匹林。
- 与华法林、其他抗血小板药联用会增加出血风险，必须由专科评估。"""


def _user(username, display_name, role, locale=None, email=None) -> User:
    return User(
        username=username,
        hashed_password=hash_password(SEED_PASSWORD),
        display_name=display_name,
        email=email or f"{username}@medical.local",
        role=role,
        locale_expertise=locale,
        requested_role=None,
        approval_status="approved",
        is_active=True,
    )


def seed_if_empty(db: Session) -> None:
    if db.query(User).first():
        return

    admin = _user("admin", "平台管理员", "admin")
    reviewer_en = _user("reviewer_en", "Emma Chen", "reviewer", "en")
    reviewer_bo = _user("reviewer_bo", "扎西措姆", "reviewer", "bo")
    reviewer_ii = _user("reviewer_ii", "阿牛木果", "reviewer", "ii")
    reviewer_qxs = _user("reviewer_qxs", "余雪梅", "reviewer", "qxs")
    zhang = _user("zhangyaoshi", "张药师（内分泌科）", "reviewer")
    li = _user("liyaoshi", "李药师（儿科）", "reviewer")
    wang = _user("wangyaoshi", "王药师（心血管）", "reviewer")
    demo = _user("demo", "演示读者", "user")
    db.add_all(
        [admin, reviewer_en, reviewer_bo, reviewer_ii, reviewer_qxs, zhang, li, wang, demo]
    )
    db.flush()

    for locale, reviewer in (
        ("en", reviewer_en),
        ("bo", reviewer_bo),
        ("ii", reviewer_ii),
        ("qxs", reviewer_qxs),
    ):
        db.add(LanguageReviewerDefault(locale=locale, reviewer_id=reviewer.id))

    now = datetime.utcnow()
    theme_hyper = Theme(
        title="高血压用药指南",
        description="面向甘孜、阿坝等高原地区的常用降压药服用方法和注意事项",
        priority="medium",
        source="hot",
        search_count=156,
        affected_users_note="预计12.5万患者",
        assigned_to_id=wang.id,
        deadline=date.today() - timedelta(days=20),
        status="published",
        origin_query="高血压药副作用",
        created_at=now - timedelta(days=40),
    )
    theme_child = Theme(
        title="儿童安全用药注意事项",
        description="凉山等民族地区儿童剂型、退热药和抗生素合理使用",
        priority="medium",
        source="hot",
        search_count=89,
        affected_users_note="预计8.3万家庭",
        assigned_to_id=li.id,
        deadline=date.today() - timedelta(days=10),
        status="published",
        origin_query="儿童用药",
        created_at=now - timedelta(days=30),
    )
    theme_xyz = Theme(
        title="新型降糖药XYZ副作用",
        description="患者集中搜索该新药的胃肠道和低血糖风险，尚无对应科普文章",
        priority="high",
        source="unmet",
        search_count=73,
        affected_users_note="预计1.2万患者",
        assigned_to_id=zhang.id,
        deadline=date.today() + timedelta(days=3),
        status="in_progress",
        origin_query="新型降糖药XYZ副作用",
        created_at=now - timedelta(days=3),
    )
    theme_antibiotic = Theme(
        title="儿童抗生素合理使用",
        description="区分病毒感染与细菌感染，减少不必要的抗生素",
        priority="medium",
        source="unmet",
        search_count=42,
        affected_users_note="预计0.8万家庭",
        assigned_to_id=li.id,
        deadline=date.today() + timedelta(days=7),
        status="in_progress",
        origin_query="儿童抗生素",
        created_at=now - timedelta(days=7),
    )
    theme_preg = Theme(
        title="孕妇安全失眠用药指南",
        description="孕期失眠的非药物方法和可用药物边界",
        priority="high",
        source="unmet",
        search_count=58,
        affected_users_note="预计0.9万孕妇",
        deadline=date.today() + timedelta(days=4),
        status="unassigned",
        origin_query="孕妇失眠用药",
        created_at=now - timedelta(days=6),
    )
    theme_inter = Theme(
        title="高血压药物相互作用",
        description="降压药与感冒药、中成药的联用风险",
        priority="medium",
        source="hot",
        search_count=89,
        affected_users_note="预计2.1万患者",
        assigned_to_id=wang.id,
        deadline=date.today() + timedelta(days=10),
        status="in_progress",
        origin_query="高血压药物相互作用",
        created_at=now - timedelta(days=14),
    )
    theme_elder = Theme(
        title="老年人用药注意事项",
        description="民族地区老年人多重用药、肝肾功能减退时的剂量调整",
        priority="low",
        source="trend",
        search_count=156,
        affected_users_note="预计3.5万老年人",
        deadline=date.today() + timedelta(days=20),
        status="unassigned",
        origin_query="老年人用药",
        created_at=now - timedelta(days=20),
    )
    db.add_all(
        [theme_hyper, theme_child, theme_xyz, theme_antibiotic, theme_preg, theme_inter, theme_elder]
    )
    db.flush()

    aspirin = Article(
        theme_id=None,
        author_id=wang.id,
        category="side_effect",
        title="阿司匹林胃肠道反应及预防措施",
        body=ASPIRIN_BODY,
        status="published",
        view_count=85000,
        published_at=now - timedelta(days=3),
        created_at=now - timedelta(days=10),
    )
    hyper = Article(
        theme_id=theme_hyper.id,
        author_id=wang.id,
        category="medication_guide",
        title="高血压用药指南",
        body=HYPERTENSION_BODY,
        status="published",
        view_count=125000,
        published_at=now - timedelta(days=18),
        created_at=now - timedelta(days=25),
    )
    children = Article(
        theme_id=theme_child.id,
        author_id=li.id,
        category="special_population",
        title="儿童安全用药注意事项",
        body=CHILDREN_BODY,
        status="published",
        view_count=83000,
        published_at=now - timedelta(days=8),
        created_at=now - timedelta(days=15),
    )
    aspirin_guide = Article(
        theme_id=None,
        author_id=wang.id,
        category="medication_guide",
        title="用药指南：阿司匹林正确服用方法",
        body=ASPIRIN_GUIDE_BODY,
        status="published",
        view_count=34000,
        published_at=now - timedelta(days=12),
        created_at=now - timedelta(days=16),
    )
    interaction_draft = Article(
        theme_id=theme_inter.id,
        author_id=wang.id,
        category="medication_guide",
        title="高血压药物相互作用",
        body="草稿：整理钙通道阻滞剂与西柚、感冒药中伪麻黄碱的相互作用要点。",
        status="draft",
        created_at=now - timedelta(days=2),
    )
    db.add_all([aspirin, hyper, children, aspirin_guide, interaction_draft])
    db.flush()

    def add_tr(article, locale, title, body, status, reviewer, comment=""):
        row = ArticleTranslation(
            article_id=article.id,
            locale=locale,
            title=title,
            body=body,
            status=status,
            reviewer_id=reviewer.id,
            translated_at=now - timedelta(days=2),
            reviewed_at=now - timedelta(days=1) if status == "approved" else None,
            review_comment=comment,
        )
        db.add(row)
        db.flush()
        db.add(
            ApprovalRecord(
                translation_id=row.id,
                actor_id=admin.id,
                action="assign",
                comment="案例数据：默认语言审批人",
            )
        )
        if status == "approved":
            db.add(
                ApprovalRecord(
                    translation_id=row.id,
                    actor_id=reviewer.id,
                    action="approve",
                    comment=comment or "案例：专业审核通过",
                )
            )

    add_tr(
        aspirin,
        "en",
        "Aspirin-related gastrointestinal reactions and prevention",
        "Aspirin may cause nausea, stomach pain or gastrointestinal bleeding. Take it with meals, avoid heavy drinking, and seek care for black stools.",
        "approved",
        reviewer_en,
        "英文医学表述准确，已通过",
    )
    add_tr(
        aspirin,
        "bo",
        "ཨ་སི་ཕི་རིན་གྱི་ཕོ་བའི་འགྱུར་བ་དང་སྔོན་འགོག",
        "ཨ་སི་ཕི་རིན་གྱིས་ཕོ་ན་བ་དང་ཁྲག་འཛག་སྲིད། ཟས་དང་མཉམ་དུ་འཐུང་དགོས། ཁོག་པ་ནག་པོ་བྱུང་ན་མྱུར་དུ་སྨན་ཁང་དུ་འགྲོ།",
        "pending_review",
        reviewer_bo,
    )
    add_tr(
        aspirin,
        "ii",
        "ꀉꌠꀊꄀꑟꀋꃅꇬꌦꀋꄉ",
        "阿司匹林可引起恶心、胃痛甚至消化道出血。请随餐服用；出现黑便立即就医。（彝文对照演示稿）",
        "pending_review",
        reviewer_ii,
    )
    add_tr(
        aspirin,
        "qxs",
        "Asipilin pho-bu njaq gga qeq",
        "Asipilin khue pho-bu njaq. Zes daq mian-du thuq. Pho-bu naq-bo byuq-na myu du sman-khang khue.（羌语拼音演示稿）",
        "pending_review",
        reviewer_qxs,
    )

    add_tr(
        hyper,
        "en",
        "Hypertension medication guide",
        "Take blood pressure medicines on a regular schedule. Do not double the dose after a missed tablet. Monitor dizziness, cough and kidney function.",
        "approved",
        reviewer_en,
    )
    add_tr(
        hyper,
        "bo",
        "ཁྲག་ཤེད་མཐོ་བའི་སྨན་འཐུང་ལམ་སྟོན",
        "ཁྲག་ཤེད་སྨན་ཉིན་ལྟར་དུས་ཚོད་གཅིག་ཏུ་འཐུང་དགོས། བརྗེད་ན་ཚད་གཉིས་མ་འཐུང་།",
        "approved",
        reviewer_bo,
    )
    add_tr(
        hyper,
        "ii",
        "ꄮꇐꃅꌦꀋꄉꇬꀋꃅ",
        "降压药须每日固定时间服用，漏服后不可一次加倍。高原地区出现明显头晕应尽快复诊。（彝文对照演示稿）",
        "approved",
        reviewer_ii,
    )
    add_tr(
        hyper,
        "qxs",
        "Njeq-xse jo thuq lam",
        "Njeq-xse jo nyin gguax thuq. Luq-na tshad-gnyis ma thuq.（羌语拼音演示稿）",
        "approved",
        reviewer_qxs,
    )

    add_tr(
        children,
        "en",
        "Safe medicine use in children",
        "Children are not small adults. Use paediatric formulations, dose by weight, and do not combine two fever medicines.",
        "pending_review",
        reviewer_en,
    )
    add_tr(
        children,
        "bo",
        "བྱིས་པའི་སྨན་བདེ་འཇགས་སྤྱོད་ཐབས",
        "བྱིས་པ་ནི་ཆེ་གྲས་ཀྱི་ཆུང་འགྱུར་མིན། ལུས་པོའི་ལྗིད་ཚད་ལྟར་སྨན་ཚད་བཅད་དགོས།",
        "pending_review",
        reviewer_bo,
    )
    add_tr(
        children,
        "ii",
        "ꀋꁮꃅꌦꀋꄉꇬꀋꃅ",
        "儿童不是缩小版的成人，须按体重选用儿童剂型，不要同时使用两种退热药。（彝文对照演示稿）",
        "pending_review",
        reviewer_ii,
    )
    add_tr(
        children,
        "qxs",
        "Tshuax-mi jo se ddeu",
        "Tshuax-mi daren ma ni. Lus-ljid ddeu jo se. Tuire jo nyis ma se.（羌语拼音演示稿）",
        "pending_review",
        reviewer_qxs,
    )

    add_tr(
        aspirin_guide,
        "en",
        "How to take aspirin correctly",
        "Swallow enteric-coated tablets whole with food. Tell your surgeon you take aspirin before procedures.",
        "approved",
        reviewer_en,
    )
    add_tr(
        aspirin_guide,
        "bo",
        "ཨ་སི་ཕི་རིན་ཇི་ལྟར་འཐུང་དགོས",
        "རྒྱུ་མའི་ཞུ་སྨན་རིལ་བུ་མ་བཅག་པར་འཐུང་། གཤག་བཅོས་སྔོན་ལ་སྨན་པར་ཤོད།",
        "rejected",
        reviewer_bo,
    )
    add_tr(
        aspirin_guide,
        "ii",
        "ꀉꌠꀊꄀꑟꃅꌦꀋꄉ",
        "肠溶片应整片吞服，不要嚼碎；手术前告知医师正在服用阿司匹林。（彝文对照演示稿）",
        "pending_review",
        reviewer_ii,
    )
    add_tr(
        aspirin_guide,
        "qxs",
        "Asipilin qha ddeu",
        "Ril-bu ma bcag-par thuq.（羌语拼音演示稿）",
        "failed",
        reviewer_qxs,
    )
    failed = (
        db.query(ArticleTranslation)
        .filter(ArticleTranslation.article_id == aspirin_guide.id, ArticleTranslation.locale == "qxs")
        .first()
    )
    if failed:
        failed.error_message = "案例：译文接口超时，可在内容管理中重试"
        failed.body = ""
        failed.title = ""

    queries = [
        ("阿司匹林", True, 3, 40),
        ("阿司匹林 肠胃", True, 2, 18),
        ("高血压药副作用", True, 1, 22),
        ("高血压用药指南", True, 1, 15),
        ("儿童用药", True, 1, 12),
        ("感冒药选择", True, 0, 8),
        ("新型降糖药XYZ副作用", False, 0, 73),
        ("孕妇失眠用药", False, 0, 58),
        ("儿童抗生素", False, 0, 42),
        ("老年人用药", False, 0, 20),
        ("胃药饭前吃还是饭后吃", False, 0, 9),
        ("糖尿病用药时间", True, 0, 6),
    ]
    logs = []
    for query, has_results, count, times in queries:
        for i in range(times):
            logs.append(
                SearchLog(
                    query=query,
                    user_id=demo.id if i % 4 == 0 else None,
                    has_results=has_results,
                    result_count=count,
                    created_at=now - timedelta(hours=i * 2 + (0 if has_results else 1)),
                )
            )
    db.add_all(logs)
    db.commit()


def _get_or_create_reviewer(db: Session, locale: str) -> User:
    username, display_name = REVIEWER_PROFILES[locale]
    user = db.query(User).filter(User.username == username).first()
    if user is None:
        user = _user(username, display_name, "reviewer", locale)
        db.add(user)
        db.flush()
        return user
    user.role = "reviewer"
    user.locale_expertise = locale
    user.is_active = True
    user.display_name = user.display_name or display_name
    return user


def ensure_drug_aliases(db: Session) -> None:
    for generic_name, alias, kind in DRUG_ALIASES:
        row = (
            db.query(DrugAlias)
            .filter(DrugAlias.generic_name == generic_name, DrugAlias.alias == alias)
            .first()
        )
        if row is None:
            db.add(DrugAlias(generic_name=generic_name, alias=alias, kind=kind))
        else:
            row.kind = kind
    db.commit()


def ensure_locales(db: Session) -> None:
    """Align existing databases with en/bo/ii/qxs after a locale change."""
    reviewers = {locale: _get_or_create_reviewer(db, locale) for locale in LOCALES}

    for username in LEGACY_REVIEWERS:
        legacy = db.query(User).filter(User.username == username).first()
        if legacy:
            legacy.is_active = False

    db.query(LanguageReviewerDefault).filter(~LanguageReviewerDefault.locale.in_(LOCALES)).delete(
        synchronize_session=False
    )
    for locale, reviewer in reviewers.items():
        row = db.get(LanguageReviewerDefault, locale)
        if row is None:
            db.add(LanguageReviewerDefault(locale=locale, reviewer_id=reviewer.id))
        else:
            row.reviewer_id = reviewer.id

    stale = (
        db.query(ArticleTranslation)
        .filter(~ArticleTranslation.locale.in_(LOCALES))
        .all()
    )
    stale_ids = [row.id for row in stale]
    if stale_ids:
        db.query(ApprovalRecord).filter(ApprovalRecord.translation_id.in_(stale_ids)).delete(
            synchronize_session=False
        )
        db.query(ArticleTranslation).filter(ArticleTranslation.id.in_(stale_ids)).delete(
            synchronize_session=False
        )

    published = db.query(Article).filter(Article.status == "published").all()
    prefixes = {"en": "[EN]", "bo": "[BO]", "ii": "[II]", "qxs": "[QXS]"}
    for article in published:
        existing = {
            row.locale
            for row in db.query(ArticleTranslation)
            .filter(ArticleTranslation.article_id == article.id)
            .all()
        }
        for locale in LOCALES:
            if locale in existing:
                continue
            prefix = prefixes[locale]
            db.add(
                ArticleTranslation(
                    article_id=article.id,
                    locale=locale,
                    title=f"{prefix} {article.title}",
                    body=f"{prefix}\n{article.body}",
                    status="pending_review",
                    reviewer_id=reviewers[locale].id,
                )
            )
    db.commit()
