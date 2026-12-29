# Shift Roster · 排班表生成器

填店员名单，点一下，自动生成一周排班表 + 工时统计 + 缺人告警。本地运行，名单不上传。

## 在线用（打开即用）
https://wuqi296441342.github.io/shift-roster/

## 两种用法
- **网页版**：打开上面链接，填店名/班次/员工（免费 3 人）→ 生成 → 导出 CSV / 打印。
- **命令行版**（零依赖单文件 Python）：
  ```bash
  python shift_roster.py demo
  python shift_roster.py run staff.csv --out roster.csv
  ```
  员工 CSV：`name,max_hours,off_days`（off_days 1-7 = 周一到周日）

## 规则
- 每人每周上限小时数、休息日可自己改
- 优先排工时少的人（公平轮转）
- 一个人一天不排两个班；每周至少留出你设的休息日
- 自动提示缺人岗位 + 谁超了工时

## 免费 / Pro
- 免费：最多 3 名员工
- Pro（¥39 买断，不限人数多店可用）：爱发电自动发码
