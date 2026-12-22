# 订阅到期台账

给自己记订阅到期日的小工具。把条目放进一个 JSON 或 CSV 文件，给它一个基准日期，它会算出哪些快到期、按还剩多少天排好，并把已经提醒过的记下来；下次再跑，同一批到期项不会重复念一遍。

只用到 Python 标准库，离线可跑，不联网，也不读任何账号或凭据。

## 跑一下

不用安装，在项目目录里执行随仓示例：

```sh
python3 -m subledger demo
```

示例数据和日期都是编的，不会改你电脑上的任何状态文件。想换输出样式就加 `--format json` 或 `--format markdown`。

## 用自己的台账

准备一个 `.json` 或 `.csv` 文件，字段是 `name`、`due_date`、`cycle`，另外可选 `note` 和 `tags`。`due_date` 写成 `YYYY-MM-DD`；`cycle` 支持 `weekly`、`monthly`、`quarterly`、`yearly`、`once`；CSV 里多个标签用分号隔开。

```sh
PYTHONPATH=src python3 -m subledger ledger --input examples/ledger.json --date 2026-12-22 --within 30
```

`--date` 不填就取当天，`--within` 默认 30 天，已经过期的也会排在最前面。`--format` 可以选 `table`（默认）、`json` 或 `markdown`。默认只算不写，加 `--commit` 才会把这次的新提醒记进 `--state` 指定的文件（默认是仓库根目录下的 `state/reminders.json`）。重复执行时，已记过的到期项会从待提醒列表里消失；想连它们一起看，加 `--all`。

台账里如果有某一条写坏了，比如日期格式不对或少了名称，会在 stderr 里报出是第几条、哪里不对，其余条目照常出表。整个文件读不了、或者状态文件坏了，才会直接报错退出。

`examples/` 里放了几份编造的示例台账和一份示例状态文件，可以拿来对格式、试幂等效果。自己真实用的状态文件建议放在仓库根目录的 `state/` 下，这个目录已经被 `.gitignore` 忽略；`examples/state/` 里那份是随仓示例，不受影响。

## 本地检查

```sh
python3 -m compileall -q src tests scripts
python3 scripts/lint.py
PYTHONPATH=src python3 -m unittest discover -s tests -v
```

`scripts/lint.py` 用标准库做语法、风格、未用导入和脱敏扫描，也会检查文档里别出现模板腔措辞。代码、测试和 CI 都没有第三方依赖；CI 在几个 Python 版本上跑上面这几条命令。

许可见 [LICENSE](LICENSE)。
