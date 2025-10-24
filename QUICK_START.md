# 新一代页面知识图谱采集系统 - 快速启动指南

## 🚀 快速开始

### 方法一：使用启动脚本（推荐）

1. **双击运行启动脚本**
   ```bash
   双击 start_system.bat
   ```

2. **选择运行方式**
   ```bash
   # 直接指定URL
   python run_new_system.py --url https://example.com

   # 使用预配置的平台
   python run_new_system.py --platform sauce_demo

   # 使用自定义配置文件
   python run_new_system.py --platform github --config config/new_system_config.yaml
   ```

### 方法二：命令行直接运行

#### 基本用法
```bash
# 直接采集单个页面
python run_new_system.py --url https://www.saucedemo.com

# 使用预配置平台
python run_new_system.py --platform sauce_demo

# 指定配置文件
python run_new_system.py --platform github --config config/new_system_config.yaml

# 指定输出目录
python run_new_system.py --url https://example.com --output my_reports
```

#### 高级用法
```bash
# 使用混合模式（推荐）
python run_new_system.py --url https://example.com --config config/new_system_config.yaml

# 无头模式运行（适合服务器环境）
python run_new_system.py --url https://example.com --config config/new_system_config.yaml

# 查看详细帮助
python run_new_system.py --help
```

## 📋 配置说明

### 主要配置文件

- `config/new_system_config.yaml` - 主配置文件
- `run_new_system.py` - 主程序入口
- `start_system.bat` - Windows启动脚本

### 关键配置项

```yaml
# 数据库连接
neo4j:
  uri: "bolt://localhost:7687"
  user: "neo4j"
  password: "password"
  database: "page_graphs"

# 浏览器设置
playwright:
  headless: false  # 是否显示浏览器界面
  timeout: 30000
  viewport:
    width: 1280
    height: 720

# 采集策略
page_deduplication:
  max_depth: 5
  max_pages: 100
  fingerprint_type: "hash_summary"

# 动态监控
dynamic_monitor:
  enabled: true
  monitoring_interval: 2

# 手动干预
manual_intervention:
  default_mode: "hybrid"  # 混合模式

# Iframe处理
iframe_handler:
  enable_auto_detection: true
  max_iframes_per_page: 50

# 分阶段采集
phase_collection:
  phases:
    static_analysis:
      enabled: true
      max_elements: 1000
    interactive_exploration:
      enabled: true
      max_elements: 500
```

## 🎯 预配置平台

系统内置了几个常用的测试平台：

| 平台名称 | URL | 描述 |
|---------|-----|------|
| `sauce_demo` | https://www.saucedemo.com | Sauce Demo测试网站 |
| `github` | https://github.com | GitHub代码托管平台 |
| `stackoverflow` | https://stackoverflow.com | Stack Overflow技术社区 |
| `wikipedia` | https://zh.wikipedia.org | 维基百科 |
| `example` | https://example.com | 示例网站 |

## 🔧 使用示例

### 示例1：基本使用
```bash
# 采集Sauce Demo网站
python run_new_system.py --platform sauce_demo

# 输出结果
# ========================================
# 页面知识图谱构建完成!
# ========================================
# 目标URL: https://www.saucedemo.com
# 平台名称: sauce_demo
# 会话ID: session_xxxxxxxx
# 元素数量: 150
# 关系数量: 200
# 耗时: 45.23秒
# ========================================
```

### 示例2：自定义配置
```bash
# 创建自定义配置文件
# config/my_config.yaml
neo4j:
  uri: "bolt://localhost:7687"
  user: "neo4j"
  password: "your_password"

playwright:
  headless: true
  timeout: 60000

# 使用自定义配置
python run_new_system.py --url https://example.com --config config/my_config.yaml
```

### 示例3：批量采集
```bash
# 创建批量采集脚本
# batch_collect.py
import asyncio
import subprocess

async def collect_platforms():
    platforms = ['sauce_demo', 'github', 'stackoverflow']

    for platform in platforms:
        print(f"正在采集: {platform}")
        result = subprocess.run([
            'python', 'run_new_system.py',
            '--platform', platform,
            '--config', 'config/new_system_config.yaml'
        ], capture_output=True, text=True)

        if result.returncode == 0:
            print(f"✓ {platform} 采集成功")
        else:
            print(f"✗ {platform} 采集失败: {result.stderr}")

if __name__ == "__main__":
    asyncio.run(collect_platforms())
```

## 📊 输出结果

### 1. JSON格式报告
系统会生成详细的JSON格式报告，包含：
- 会话信息
- 采集摘要
- 详细统计
- 监控数据
- 配置信息

### 2. Markdown格式报告
同时生成Markdown格式的报告，便于阅读和分享。

### 3. 图数据库存储
所有数据会自动存储到Neo4j数据库中，可以通过Cypher查询进行数据分析。

## 🔍 故障排除

### 常见问题

#### 1. Neo4j连接失败
```bash
# 检查Neo4j服务是否运行
neo4j status

# 如果未运行，启动Neo4j
neo4j start
```

#### 2. Playwright浏览器安装失败
```bash
# 重新安装Playwright
python -m playwright install

# 安装特定浏览器
python -m playwright install chromium
python -m playwright install firefox
```

#### 3. 依赖包缺失
```bash
# 安装必要的依赖
pip install playwright neo4j pyyaml beautifulsoup4
```

#### 4. 权限错误
```bash
# 确保有写入权限
mkdir -p reports logs debug
```

### 日志查看
```bash
# 查看运行日志
tail -f logs/page_graph_builder.log

# 查看错误日志
grep "ERROR" logs/page_graph_builder.log
```

## 🎉 高级功能

### 1. 手动干预模式
```yaml
manual_intervention:
  default_mode: "manual_only"  # 完全手动
```

### 2. 深度采集
```yaml
page_deduplication:
  max_depth: 10
  max_pages: 500
```

### 3. 性能优化
```yaml
performance:
  memory_limit: 512
  cpu_limit: 80
  cleanup_old_data: true
```

## 📝 注意事项

1. **首次使用**：请确保Neo4j服务正在运行
2. **网络连接**：确保网络连接正常，能够访问目标网站
3. **浏览器兼容性**：系统支持Chrome、Firefox、WebKit等主流浏览器
4. **内存使用**：采集大量页面时注意内存使用情况
5. **法律合规**：请确保采集行为符合目标网站的使用条款

## 📞 技术支持

如遇到问题，请检查：
1. 日志文件：`logs/page_graph_builder.log`
2. 配置文件：`config/new_system_config.yaml`
3. 网络连接
4. 依赖包版本

---

**新一代页面知识图谱采集系统** - 让网页智能化采集变得简单高效！ 🚀