# 节假日只读模式工具包

[English](README.md) | [中文](README.zh-CN.md)

**给小网站一键生成节假日只读/关站配置：nginx/Apache 片段、维护页、回滚清单，一份 JSON 配置全搞定。**

![Overview](docs/overview.png)

越来越多团队节假日主动关站或冻结站点，而不是留人值守。半夜手改配置最容易改崩。本工具从一份 JSON 生成全部文件，你审阅后自己 include——它绝不直接动你的线上服务器。

```mermaid
flowchart LR
  A[config.json 时间窗] --> B[generate 生成]
  B --> C[nginx / Apache 片段]
  B --> D[maintenance.html]
  B --> E[ROLLBACK.md 回滚清单]
  C --> F[审阅、测试、reload]
```

## 快速开始

```bash
python3 holiday_mode.py generate --config sample/config.json --outdir out
python3 holiday_mode.py check --config sample/config.json --at 2027-01-02T12:00:00+08:00
# INSIDE holiday window (readonly, ...) -> 退出码 0；窗口外 -> 4
```

## 两种模式

| 模式 | 读（GET/HEAD） | 写（POST/PUT/…） | 健康检查路径 |
|---|---|---|---|
| `readonly` 只读 | 正常 | 503 + Retry-After | 白名单放行 |
| `closed` 关站 | 维护页 | 维护页 | 白名单放行 |

## 几个刻意的设计

- **503 + Retry-After，不是 200**：搜索引擎会稍后重试，而不是把维护页收录进去。
- **robots.txt 不封禁**：关站期间全站 Disallow 可能掉收录，生成文件里写明了原因。
- **回滚是清单不是祈祷**：备份、配置测试、reload（不 restart）、双向验证。

## 诚实限制

- 白名单路径片段假设上游是 `proxy_pass http://127.0.0.1:8080`，按你的环境改。
- 只生成不应用：不 SSH、不自动 reload，这是刻意的。
- 先在测试环境验证，`location` 顺序写错会遮住应用。

Python 3 标准库，零依赖。测试：`python3 -m unittest discover -s tests`（12 个）。
