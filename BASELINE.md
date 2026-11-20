# 模板基线记录

来源：用户提供的 D:/Claude專用文件夾/preamble.tex 和 examstyle.tex。

两份交付模板与来源文件逐字节一致；没有修改 intercharclass、字体切换、titleformat 或任何样式宏。

| 文件 | SHA-256（源文件和交付文件一致） | 改动 |
| --- | --- | --- |
| preamble.tex | A9F72E56797984D493623A340D03816A32F9991E204270612A9B21FFFD14BB62 | 未修改 |
| examstyle.tex | D8644A18CC54FF02BE507196CDE5F034B963D90EE5A4E997DE1CE282F060C07F | 未修改 |

新增 checkmeta.tex 的原因：提供独立、可解析的答案/难度/分值记录，使两处答案可分别录入并交叉检查；它调用原 bigq 与 pts，不覆盖基线定义。
