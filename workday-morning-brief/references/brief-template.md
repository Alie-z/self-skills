# Brief Template

Use this exact section order and Wave-friendly layout:

```markdown
# 工作日晨间简报

YYYY-MM-DD · Asia/Shanghai

**今日重点**
- 日程：
- TAPD：
- 风险/提醒：

---

## 1. 日程
**状态**：

**建议**：

## 2. TAPD 代办
**概览**：

**优先处理**
1.
2.
3.

**建议**：

## 3. GitHub 趋势
**口径**：

**Top5**
1.
2.
3.
4.
5.

**判断**：

## 4. AI 重要动态
- **OpenAI**：
- **Anthropic**：
- **Gemini / Apple**：

**影响**：

## 5. 前端动态
- **浏览器/平台**：
- **框架/工具链**：

**建议**：

## 6. 前端 × AI 新技术
**关注**
1.
2.
3.

**可试用方向**：
-

**判断**：

## 7. 今日注意事项
**热点**
1.
2.
3.

**行动提醒**
-

## 8. 优先行动
1.
2.
3.
```

## Writing rules

- 面向当天工作开始前快速阅读
- 每个分区控制在 2-4 个短块；不要写成大段连续文字
- 优先写会影响当天决策、联调、安排、升级判断的内容
- 不要堆砌新闻
- GitHub Top5 优先用最近 7 天热度口径；拿不到可靠新增 Star 时，明确改用 weekly/trending fallback
- `前端 × AI 新技术` 必须关注前端工程师可实际采用的 AI 技术，不写泛泛的模型新闻；优先覆盖 `ai-elements-vue`、Vercel `AI SDK`、AI Elements、shadcn/shadcn-vue AI 组件、streaming UI、tool-call UI、reasoning/source citation UI、agent debugging UX 等方向
- 该模块每次选择 2-3 个可靠来源即可；优先官方文档、GitHub repo、框架/库官方 blog，避免把未验证的社区传闻写成事实
- 公开资讯尽量带来源链接，但每个分区最多 3 个链接；链接文字要短，不要裸露长 URL
- 今日热点新闻控制在 3-5 条
- 可行动提醒只保留有实际行动价值的内容
- 优先行动最多 3 条，并说明原因
- 不要使用 `内容：`、`判断/影响/建议：` 作为列表项前缀
- 不要使用三级及以上标题；Wave 中只使用一个 `#` 标题和多个 `##` 分区
- 列表项尽量一行一个意思；单个列表项不要超过 2 句话
- 私有数据和公开信息分开写；不要把大量来源链接塞进同一个句子
