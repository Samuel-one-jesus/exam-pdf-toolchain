# 中文考试卷 PDF 工具链

模板、结构校验与 Linux 构建工具。示例和 fixtures 只有排版占位文字、测试记录及化学解析器夹具，没有考试题目或解析正文。

## 安装与完整验收

支持 Debian 12 / Ubuntu、Python 3.9+：

```bash
chmod +x install-deps.sh build.sh test.sh
./install-deps.sh
./test.sh
```

依赖缺失时安装 XeLaTeX、必需宏包、Noto CJK、TeX Gyre、Poppler、Python、SymPy 和 coverage；普通用户需要 sudo。依赖齐全时不运行 apt。也可以：

```bash
docker build -t exam-pdf-toolchain .
docker run --rm -v "$PWD/output:/toolchain/output" exam-pdf-toolchain
```

## 模板基线及新增渲染

两份基线 `preamble.tex`、`examstyle.tex` 保持逐字节不变，见 `BASELINE.md`。不改变 intercharclass、字体切换、标题的 `\raggedright`、`\pts` 或 jx 样式。

`preamble.tex` 自带 documentclass，主文件不要重复声明：

```tex
\input{../preamble.tex}
\input{../examstyle.tex}
\input{../checkmeta.tex}
\begin{document}
\input{fragments/questions.tex}
\input{fragments/answers.tex}
\end{document}
```

`checkmeta.tex` 中的数据宏同时渲染其录入值：

- 答案速查表是题号、答案、考试水平三行一组的紧凑横向网格；每组最多 10 题，尽量均分为 7–10 题。17 题自动分成 9+8。总题数不足或最后不足一组时允许短组；每个小网格作为整体分页。
- `\AnswerDetail` 自动开始一个使用原 jx 样式、可跨页的解析框，标题为“第 N 题　答案：X　（考试水平 A；难度 基础）”。正文接在宏后，下一次调用会关闭上一个框；`\end{detailedanswers}` 关闭最后一个框。不要手动再套 jx。

## 四参数答案协议

这是明确的接口升级：旧的三参数宏、数字 1–5 难度均不再接受。没有默认考试水平，没有平行映射表，不从难度推断考试水平。

| 宏 | 参数 |
| --- | --- |
| `\AnswerKeyEntry{题号}{答案}{考试水平}{难度}` | 置于 answerkey 环境 |
| `\AnswerDetail{题号}{答案}{考试水平}{难度}` | 置于 detailedanswers 环境 |

取值域：

- 答案：A / B / C / D。
- 考试水平：A 识记 / B 理解 / C 掌握 / D 综合运用。
- 难度：基础 / 中档 / 较难。

两个环境各出现一次，每个题号在两处各录入一次。答案、考试水平、难度分别逐题交叉检查；任一不符、漏项、重复题号或非法值均失败。题号用 ASCII 字母/数字开头，后续可以包含字母、数字、下划线、点和连字符。

数据参数必须是字面量。下面只是接口占位示例，实际正文由作者填写：

```tex
\begin{answerkey}
\AnswerKeyEntry{1}{A}{B}{中档}
\end{answerkey}
\begin{detailedanswers}
\AnswerDetail{1}{A}{B}{中档}
% 作者提供的解析片段
\end{detailedanswers}
```

## 两种 A/B/C/D 分布分别检查

**答案分布**：按题数统计答案 A/B/C/D，默认最多与最少相差不超过 1；`--max-spread` 可调整。

**考试水平分布**：按分值统计，必须明确指定目标；不使用题数比例。默认容差 ±8 **个百分点**，用 `--level-tolerance` 修改。

目标百分比在 `config/level_profiles.json`，没有硬编码进校验器：

| profile | A | B | C | D |
| --- | --- | --- | --- | --- |
| chem_intro（化工概论） | 20 | 30 | 30 | 20 |
| general_chemistry（大学化学） | 30 | 30 | 20 | 20 |

```bash
python3 check_answers.py paper/main.tex --profile chem_intro
python3 check_answers.py paper/main.tex --profile general_chemistry --level-tolerance 5
python3 check_answers.py paper/main.tex --profiles my-profiles.json --profile my_subject
python3 check_answers.py paper/main.tex --level-targets 'A=20,B=30,C=30,D=20' --max-spread 2
```

分值由 `\QuestionPoints` / `\SubquestionPoints` 取得，用 Decimal 精确加总，分母必须等于正的 `\ExamTotal`：

- 无小问的题必须有答案记录，按题满分计入。
- 有小问时，可只给父题一组答案记录，将父题满分计入该考试水平；也可不给父题记录，而给所有小问分别录入，按各小问分值计入。
- 不允许父题与其小问同时入账，不允许遗漏小问。小问合计必须等于父题满分。
- 无对应分值、分值重复或卷面总分不符均失败，不能靠漏项改变百分比分母。

## 分值协议

| 宏 | 用途 |
| --- | --- |
| `\ExamTotal{总分}` | 全卷唯一声明 |
| `\MajorQuestion{大题ID}{标题}{分值}` | 调用原 bigq 渲染 |
| `\QuestionPoints{题ID}{大题ID}{满分}` | 调用原 pts 渲染 |
| `\SubquestionPoints{小问ID}{题ID}{满分}` | 可选层级 |
| `\StepPoints{题或小问ID}{步骤ID}{分值}` | 显式评分步骤 |

`check_points.py` 检查：大题合计=总分；题目合计=大题分；小问合计=父题分；叶级题/小问的步骤合计=满分。没有拆分步骤的客观题也声明一个完整步骤。同一父项的步骤 ID 不重复。题和小问 ID 全局区分，禁止未知父项、负分或非数字分值。

## 符号化方程式及逐条豁免

```bash
python3 check_equations.py paper/main.tex
```

扫描 `\ce{...}` 中含 -> 或 <=> 的反应，用元素 Counter 和电荷校验守恒。支持原有配合物、嵌套括号、状态、电子减法、结晶水、电荷等格式，并新增正整数符号 n：

```tex
\ce{nCO + 2nH2 -> (CH2)$_n$ + nH2O}
\ce{nCO + (2n+1)H2 -> C_n H_{2n+2} + nH2O}
```

支持 n、2n、括号中的多项式系数和符号下标。按受限算术语法构造 SymPy 表达式，再展开左右差值判断是否恒为零；不代入某个 n 值冒充恒等，不调用 eval/sympify 执行输入。允许加减乘、常数分母和 0–8 次整数幂；表达式有长度和复杂度限制。`(CH2)n` 是校验器可识别的简写，实际 mhchem 排版推荐 `(CH2)$_n$`。

**待配平骨架式**、或确实超出解析范围的合法式子，使用紧邻反应上一物理行的独立注释：

```tex
% chemcheck: skip reason=待配平题干，保留未配平骨架式
\ce{Cr2O7^2- + Fe^2+ + H+ -> Cr^3+ + Fe^3+ + H2O}
```

规则：

- reason 缺失或为空会报 DIRECTIVE 错误。
- 必须紧邻下一行的一条反应；空行、跨文件、悬空指令、同一行多条 ce 或只指向非反应式均报错。
- 每次打印 `SKIPPED N equation(s) by directive`，并逐条打印方程式所在文件、行号和 reason。未豁免的式子继续正常校验。
- build.sh 显示 `BUILD CHEMCHECK: SKIPPED ...`，并保存到 chemcheck-summary.txt；逐条理由保存在 chemcheck.txt。
- 不提供全局跳过开关。原有 `--allow-empty` 仅允许确实没有反应箭头的文档，不能跳过任何已有反应。

只剥离紧接箭头的条件方括号；生成物若以配合物方括号开头，箭头后保留空格。反应物上的配合物不会被删除。`MnO4-` 的电荷为 -1，数字 4 仍为下标；`Cr2O7^2-` 的电荷为 -2。未知元素/通配基团、复杂结构语法等默认 PARSE 失败，必须修正或显式逐条说明理由。

## 构建与预览

```bash
./build.sh
./build.sh examples/grid-smoke.tex '1' output/pdf/grid chem_intro
./build.sh /path/to/main.tex '1,3-5' /path/to/output general_chemistry
EXAM_LEVEL_CONFIG=my-profiles.json EXAM_LEVEL_TOLERANCE=5 \
  ./build.sh /path/to/main.tex 1 output/pdf/custom my_subject
```

内置默认 smoke 样张声明为 chem_intro 测试配置；任何自定义主文件必须显式给出第四个参数 profile，避免猜测科目。环境变量 EXAM_LEVEL_CONFIG 可指定配置文件，EXAM_LEVEL_TOLERANCE 可调整百分点容差。

流程：依赖 → 方程式（含豁免审计）→ 四字段答案/两种分布 → 分值 → 源码预检 → XeLaTeX 两遍 → 两遍日志门禁 → 指定页 PNG。三项统计 `^! `、`Missing character`、`Overfull \hbox` 必须全部为零。任何校验、编译、渲染、越界页码或禁用宏包加载都非零退出。保留各遍日志、stdout、recorder、PDF 和 PNG。

相对路径以调用目录为准；片段中的 input/include 以主文件目录为准。支持字面量递归输入、UTF-8、普通 TeX 注释和物理行号定位。正文片段不接受宏定义、条件编译或 verbatim；这些放在前言区。编译使用 -no-shell-escape，但这不是不受信任 TeX 的安全沙箱。

## 已知排版限制

- 禁止 ctex / xeCJK；通过 recorder 检查间接加载。
- 保留 pts，不定义 dp 或 rq。
- U+2717 缺字形，用 ×；✓ 可用，预检拒绝 U+2717。
- mhchem 箭头中文条件必须放入 text，预检拒绝裸中文。
- 聚合物下标置于 ce 外，或使用上面合法的数学子脚本转义。
- enumerate 内四列选项 p{0.215\textwidth}，两列 p{0.455\textwidth}；表前独立换段。
- 长方程式用 align* 竖排，保留标题的 raggedright。

## 反例测试

```bash
python3 -m unittest discover -s tests -p test_checks.py -v
./test.sh
```

fixtures 保留错误原子/电荷、错误符号式、缺理由豁免、答案/考试水平/难度不一致、数字旧难度、分值错误和按分值统计超差等样例。测试断言错误类别及非零退出。Linux 测试还实际编译缺字形、溢出、未定义命令、合法符号式、带理由豁免、多组网格与跨页解析框。

工具检查指定写作协议和守恒/元数据一致性，不判断考试知识内容是否正确。
