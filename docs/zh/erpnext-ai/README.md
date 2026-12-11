# erpnext-ai 智能体项目

在 ERPNext 中嵌入一个「会自己干活的 AI 智能体」——通过可配置的 OpenAI 兼容接口接入大模型，对整个 ERP 做 AI 自动化管理。

## 本目录内容

| 文件 | 说明 |
| --- | --- |
| [产品介绍书.md](产品介绍书.md) | Markdown 版产品介绍（定位、架构、功能、安全、部署、验证） |
| [erpnext-ai产品介绍书.docx](erpnext-ai产品介绍书.docx) | 图文并茂 Word 版（含真实界面截图） |
| [erpnext-ai产品介绍书.pdf](erpnext-ai产品介绍书.pdf) | PDF 版（6 页） |
| [07-推进路线图.md](07-推进路线图.md) | 项目推进阶段、真机测试结论、变更记录 |
| [08-测试报告.md](08-测试报告.md) | 全面测试报告（P1–P8 问题与修复结果） |
| [images/](images/) | 5 张真实运行界面截图 |

## 代码位置

智能体 App 源码位于仓库 [`apps/erpnext_ai/`](../../apps/erpnext_ai/)，是一个独立的 Frappe 原生 App，不改 ERPNext 源码。

## 快速了解

- **一句话定位**：用自然语言驱动 ERP——查库存、建单据、跑报表、审批工作流。
- **核心能力**：智能体配置、会话管理、任务规划树、工具注册与白名单、运行日志、长期记忆。
- **安全**：会话越权防护、高危操作二次审批、敏感 DocType 黑名单、SQL 注入防护、密钥加密存储。
- **部署**：`bench get-app erpnext_ai` → `install-app` → `migrate` → `build`，三步完成。

详见 [产品介绍书.md](产品介绍书.md)。
