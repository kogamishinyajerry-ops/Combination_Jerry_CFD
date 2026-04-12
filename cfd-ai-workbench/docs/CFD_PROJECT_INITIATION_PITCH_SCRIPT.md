# CFD-AI Workbench 项目立项汇报逐页讲稿

> 适用场景：10 页左右、10-12 分钟的立项汇报  
> 配套页面：`docs/CFD_PROJECT_INITIATION_PITCH_DECK.html`

## 开场总述

各位老师、各位同事，大家好。

今天我想汇报的，不是一个“能不能让 AI 帮我们跑一次 CFD”的小工具，也不是一个展示性质的 Demo 页面。我们真正想立项的，是一套面向 physics-critical 工程流程的、可解释、可审计、可扩展、可持续学习的智能仿真系统。CFD 是它的第一个验证场，而不是它的终点。

---

## 第1页｜从“自动跑一次 CFD”到“可治理的工程智能系统”

这一页我想先回答一个最根本的问题：为什么现在要做这个项目。

我们看到的真实问题，并不是“求解器能不能启动”，而是从几何输入到仿真执行，再到质量判断和人工接管，这条链路是断开的。很多团队能做局部自动化，但很难把几何语义、运行时配置、质量门控和失败治理连成一个整体。

所以我们这次立项，不是为了做一个黑盒 AI 求解器，而是为了建立一条可解释、可审计、可扩展的智能仿真闭环。换句话说，我们的目标不是替代工程流程，而是把工程流程从割裂状态，升级成一个能够稳定运行、能够留下证据、能够持续积累知识的系统。

这一页最重要的一句是：

> 我们要立项的，不是一个黑盒 AI 工具，而是一套可治理的工程智能系统。

---

## 第2页｜行业痛点：为什么现有流程不够

这一页要回答的是，为什么传统自动化和单点 AI 都不足以真正解决工程问题。

当前行业里的问题，大致有三类。

第一类，是 geometry 到 solver 的断层。上游 CAD、STL、几何语义理解，往往不能稳定地转成下游可执行的 case setup。结果就是边界角色容易丢，网格意图很难继承，初场先验也无法复用。

第二类，是自动化到治理的断层。很多脚本可以把流程串起来，但一旦失败，系统很难回答：到底哪里出了问题，是否还能继续，是否需要人工升级，谁接管了问题。

第三类，是 AI 使用边界不清。有些方案一上来就让大模型直接改 solver 配置、直接改边界条件、直接改物理参数。短期看起来很快，但在 physics-critical 场景里，这意味着不可审计、不可追责、不可解释。

所以我们认为，真正缺的不是“再自动一点”，而是“让自动化结果可解释、可审计、可接管”。

---

## 第3页｜总体方案：三层技术路线

针对刚才这三个问题，我们采用的是三层路线。

第一层，是 Geometry Intelligence SDK。它负责几何语义理解、修复意图、mesh strategy、BC strategy、initial field priors 的结构化输出。关键不是“理解几何”四个字，而是它输出的不是散乱建议，而是一套标准化 artifact bundle。

第二层，是 Runtime Harness。它负责 intake、planning、case generation、solver execution、QA gate chain、artifact persistence。真正持有运行时真相、真正决定 case 怎么生成、solver 怎么跑、QA 怎么判定的，是 runtime，而不是上游几何模块，更不是 LLM。

第三层，是 LLM Intervention Layer。它的职责不是替系统执行物理修改，而是做解释、归因、升级、恢复建议和人工协作。换句话说，LLM 在这里是治理层，不是控制层；是 advisory-only，不是 auto-execution。

这条路线最重要的意义在于，它把“几何理解”“物理执行”“人工治理”分开了。这样既能引入智能能力，又不会让 AI 直接越过物理边界。

---

## 第4页｜当前证据：6-fixture mixed-flow baseline 已经跑通

这一页是立项汇报里最关键的证据页。

我们当前已经形成了一个 `6-fixture mixed-flow baseline`，而且它不是只跑过一次，而是一个可回放、可复现的 baseline。它覆盖了 4 个 internal-flow fixture 和 2 个 external-flow fixture，包括 straight pipe、elbow duct、nozzle、backward facing step、simple bluff body、simple airfoil extrusion。

它的意义在于，我们不是拿一个 lucky case 去讲故事，而是已经证明：producer 到 consumer 到 runtime，到 QA 的整条链路，在多类简单但有代表性的场景上是成立的。

对立项来说，这比“复杂 CAD 跑通过一次”更有说服力。因为这说明系统骨架已经稳定，不是偶然成功。

这一页一定要强调：

> 当前最强的证据，不是某个案例跑过一次，而是整条链路已经形成可重放基线。

---

## 第5页｜物理证据：不是只会生成文件，而是真的形成了结果

这里我们要把系统成功，转成物理层成功。

首先，`checkMesh` 的结果说明生成的网格不是形式存在，而是可以被 solver 正常接受的输入。

其次，残差曲线说明 `simpleFoam` 真实执行过，并且形成了可解释的收敛历史。

再往下，场变量输出和可视化结果说明最终场变量确实被求解出来了，系统不是只生成了一堆日志和配置文件。

当然，我必须诚实讲，当前这还不是工业级高保真准确性验证。但它已经构成了非常重要的最小物理证据链：网格可运行，solver 可推进，结果可展示，质量可判断。

所以这一页要落的不是“我们已经做到工业级 CFD”，而是：

> 这不是脚本层成功，而是真正形成了最小物理证据链。

---

## 第6页｜工程边界：Producer / Runtime Contract 为什么重要

很多自动化系统一开始能跑，但做着做着就会变乱。原因通常是边界不清。

我们这个项目从一开始就把边界冻结得很明确：上游 `aircraft-cad-report` 是 producer，下游 `cfd-ai-workbench` 是 runtime。两者不是靠隐式逻辑耦合，而是通过稳定的 bundle contract 连接。

上游输出 5 个核心 artifacts：geometry semantics、repair plan、mesh strategy、bc strategy、initial field priors。下游负责 intake、planning、case generation、solver、QA 和 intervention governance。

这件事的价值非常大。因为它意味着后续新增几何家族、扩展新案例、甚至迁移到其他工程域，都有明确的 seam，不会变成一团互相穿透的脚本。

从立项角度说，这就是可扩展性的基础。

这一页最重要的一句是：

> 真正能扩展的系统，不是功能多，而是边界清楚。

---

## 第7页｜治理能力：AI 为什么必须保持 advisory-only

这一页我想主动回答一个担忧：AI 会不会直接改求解器、直接改物理配置？

我们的答案是，不会。至少在当前项目原则里，绝对不会作为默认模式出现。

我们现在的 intervention chain 已经形成了完整链条：从 failure attribution，到 policy decision，到 recovery playbook，到 operator approval，再到 workflow API。系统已经具备了解释、归因、建议、升级和协作的能力。

但它严格保持在 advisory-only 边界之内。也就是说，它可以给出建议，可以帮助判断，可以让操作员看到为什么这个建议出现，但它不会默认直接修改 physics-critical state，不会绕过 QA gate。

这一点非常关键。因为这既保留了 AI 的价值，也保住了工程系统最重要的可信度。

这页一定要明确讲出：

> AI 在这里是治理增强器，不是物理执行者。

---

## 第8页｜当前边界：能做到什么，不能过度承诺什么

这一页的目的，不是降温，而是增强可信度。

我们当前的阶段，不是纯概念验证，但也不是工业级完备平台。更准确地说，我们处在 `methodology prototype` 向 `platform embryo` 过渡的阶段。

当前 baseline 是 replayable smoke-and-contract target，它证明系统闭环成立，但不等于已经完成高保真工业验证。simple geometry 的成功，也不等于复杂 aircraft CAD 已经自然打通。

另外，当前 intervention 和 workflow 已经有治理雏形，但还不是完整的权限、身份、审批和执行平台。

这些边界必须讲清楚。因为真正可信的立项，不是把未来夸大，而是把现在说准，把下一步说清。

所以这页的金句是：

> 当前成果足以支撑立项，但它仍然是边界明确的 MVP，而不是已经完成的平台。

---

## 第9页｜下一阶段：如果立项，资源应该投向哪里

如果现在立项，我们不建议立刻去做大量分散扩张，而是建议沿着三条主线推进。

第一，继续稳固当前基线，把 6-fixture baseline、QA gate、planning-side knowledge loop 变成真正稳定、可持续演示、可持续复用的能力。

第二，推进第一条新的 paper reproduction 主线，也就是从 `lid_driven_cavity` 这样的标准案例开始，把 blueprint 变成真实 runtime path。这个步骤很关键，因为它会证明项目不是只能守着 BFS 和 simple geometry，而是能进入更正规的验证型案例。

第三，在这个基础上，再考虑知识向 QA 和 intervention 进一步回流，以及 producer 侧从 fixture-specific hardcoding 向更通用能力演进。

也就是说，立项后的第一目标不是盲目铺功能，而是把已经成立的闭环，推成一个真正的平台起点。

这一页要落的句子是：

> 下一步最重要的不是做更多，而是把已经成立的东西做成平台起点。

---

## 第10页｜结论：为什么建议现在立项

最后我想把整个汇报收成一句话：这个项目现在值得立项，不是因为它讲了一个宏大的 AI 愿景，而是因为它已经同时满足了四个立项条件。

第一，问题明确。我们知道行业真正的断层在哪里。

第二，路线清晰。三层架构、双 repo 边界、artifact contract、QA gate chain、advisory-only intervention，这条逻辑是完整的。

第三，证据存在。6-fixture mixed-flow baseline、solver real execution、QA chain、planning-side learning consumer，这些都不是纸面能力。

第四，边界可控。我们知道什么已经成立，什么还没有，不会把 MVP 说成工业平台。

所以我的建议是，应该立项。因为现在投入，不是在为一个模糊概念买单，而是在放大一条已经被验证成立的系统闭环。

最后用一句话收住：

> 建议立项，因为我们已经从概念阶段，走到了有证据、可治理、可扩展的系统雏形阶段。

---

## 结尾收束

如果现在不把它正式立起来，最大的损失不是少做一个 Demo，而是错过把一条已经跑通的工程闭环，固化成平台能力的窗口期。谢谢大家。
