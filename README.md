# 中医术语查询

一个纯静态的中医术语查询页面：输入中文简体、繁体、拼音或英文，按来源对照查看英文译名。

- 纯静态：HTML + CSS + JavaScript，无框架、无后台、无数据库
- 不引用任何外部字体、脚本、图片，可离线使用
- 只读查询，不收集、不上传任何输入内容

## 页面功能（第一版）

1. 搜索框：支持中文简体、繁体、拼音（带不带声调均可）、英文；完全匹配排最前，其次开头匹配，再次包含匹配。
2. 结果卡片：每条结果一张卡片，按行显示 WHO / PMPH / WFCMS 三个来源的英文译名；某个来源没有记录时显示「本数据无记录」。
3. 页脚写明数据出处与 DOI。
4. 电脑与手机均可使用。

「本数据无记录」仅表示本数据集没有收录该项信息，不代表原出版物没有收录。

## 目录结构

```
index.html            页面
css/style.css         样式
js/app.js             查询与渲染脚本
data/Result_Finial.csv  原始数据（原件副本，未改动）
data/terms.js         网页数据（由脚本生成，勿手改）
tools/build_terms.py  生成网页数据的脚本
tools/verify_terms.py 逐条核对脚本
docs/changelog.md     改动记录
```

## 本地打开

直接双击 `index.html`，用 Chrome 或 Edge 打开即可。

## 重新生成网页数据

需要 Python 3。在项目根目录运行：

```
python tools/build_terms.py
python tools/verify_terms.py
```

生成脚本只读取 `data/Result_Finial.csv`，不会修改它；核对脚本会逐条逐字段比对生成结果与原始 CSV。

## 数据来源

数据出自：<https://www.sciengine.com/CSD/doi/10.11922/csdata.2021.0009.zh>（DOI: 10.11922/csdata.2021.0009.zh）

三条英文列按列序对应：`EnglishName_1` = WHO，`EnglishName_2` = PMPH，`EnglishName_3` = WFCMS。

## 部署到 GitHub Pages

仓库推到 GitHub 后，在仓库的 Settings → Pages 中，Source 选择 `Deploy from a branch`，分支选 `main`、目录选 `/ (root)`，保存后等待一两分钟，访问 `https://<用户名>.github.io/<仓库名>/`。
