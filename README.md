# 四川民族地区药学科普平台

Vue 3 前端 + FastAPI + MySQL。主链路是：**搜索用药问题 → 无结果记未满足需求 → 主题任务 → 开始创作 → 提交医学审核 → 通过后翻译英/藏/彝/羌并进入审批 → 未审批内容对读者可见但标注「仅供参考」**。面向甘孜、阿坝、凉山等四川民族地区。

## 环境

- Node.js（前端）
- Python 3.11+
- MySQL 8/9：`localhost:3306`，用户 `root`，密码 `password`，库名 `medical`（启动时自动建库）。表名均带 `sp_` 前缀，不会覆盖该库里已有的业务表。

## 启动

```bash
# 后端
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # 按需填写 SILICONFLOW_API_KEY
uvicorn app.main:app --reload --port 8000

# 前端（另开终端）
npm install
npm run dev
```

浏览器打开 `http://localhost:5173`。前端会把 `/api` 代理到 `8000`。

检索使用 Meilisearch v1.58（内置中文分词）。在项目根目录执行 `docker compose up -d` 后，搜索按索引相关度返回。医学审核通过后写入中文；某语种待审时写入该语种标题和正文，并标记仅供参考，审批通过后去掉这个标记，驳回后不再索引该语种正文。下架时从索引删除。商品名和常见叫法在 `sp_drug_aliases`。本机没启动 Meilisearch 时，搜索退回包含匹配，并仍然能用别名命中通用名。

翻译：`.env` 里 `TRANSLATION_MODE=siliconflow` 并填写 `SILICONFLOW_API_KEY` 后，医学审核通过才会调用硅基流动生成英/藏/彝/羌译文。`TRANSLATION_MODE=stub` 仅用于本地测试占位译文。

## 案例账号

密码均为 `Password123`。

| 账号 | 角色 | 用途 |
| --- | --- | --- |
| admin | 管理员 | 用户管理、授权设置、资质管理、默认审批人、看板 |
| zhangyaoshi | 药师 | 认领「新型降糖药XYZ」并开始创作 |
| wangyaoshi | 药师 | 阿司匹林 / 高血压文章作者 |
| liyaoshi | 药师 | 儿童用药作者 |
| reviewer_en / reviewer_bo / reviewer_ii / reviewer_qxs | 英文/藏/彝/羌审批人 | 审批中心 |
| demo | 普通读者 | 搜索和阅读 |

## 注册与权限

- 普通用户：注册后立即生效，可登录搜索与阅读。
- 药师 / 语言审批人：须上传资质（PDF/JPG/PNG/WebP，最多 5 个、单文件 8MB），提交后待管理员审核，通过前不能登录。
- 管理员申请：同样进入待审核。
- 管理员在「授权设置」通过或驳回申请，在「资质管理」核验证明材料，在「用户管理」维护已通过账号（弹窗新建、重置密码、启用停用）。
- 语种名称使用「英文」（不再使用「英语」）。

## 建议走一遍的案例

1. 用 `demo` 搜索「阿司匹林」：有结果。打开藏语详情，可见「仅供参考」（藏语尚未审批）。英文阿司匹林译文已通过，无该横幅。
2. 搜索「新型降糖药XYZ副作用」：无结果，需求被记录。管理员看板「未满足需求」会增加。
3. 用 `zhangyaoshi` 登录 → 主题管理 → 对该主题「开始创作」→ 提交医学审核。再用 `admin` 或另一名药师在内容管理通过。通过后英/藏/彝/羌才进入审批队列；通过前读者搜不到这篇文章。
4. 用 `reviewer_en` 登录 → 审批中心通过英文译文后，读者再看英文不再显示「仅供参考」。
5. `admin` 可在系统设置改各语言默认审批人；在用户管理停用账号或改角色；在授权设置审核新注册；在内容管理下架已发布文章，列表保留下架人、时间和原因。
