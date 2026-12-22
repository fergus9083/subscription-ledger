# 一起改这个小工具

改动尽量小、能离线验证就好。提交前跑一遍 `python3 -m compileall -q src tests scripts`、`python3 scripts/lint.py` 和 `PYTHONPATH=src python3 -m unittest discover -s tests -v`，三条都过再发。

几条约定：

- 只依赖 Python 标准库，别引入需要联网安装的包，CI 也一样。
- 示例和单测里只用编造的名称、日期和标签，别把真实订阅、账号、金额或私有部署信息带进来。
- 新增读取格式时继续保留逐条错误隔离：一条坏数据只记一条错误，不要中断整张表。
- 状态文件仍用同目录临时文件加 `os.replace` 写入，重复运行不要改写没有变化的状态。
- 文档用平常说话的语气写清楚怎么用就行，别堆模板标题和空联系方式。
