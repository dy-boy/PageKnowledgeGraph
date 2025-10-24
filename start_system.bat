@echo off
chcp 65001 >nul
echo ========================================
echo 新一代页面知识图谱采集系统
echo ========================================
echo.

REM 检查Python环境
python --version >nul 2>&1
if %errorlevel% neq 0 (
    echo 错误: 未找到Python环境，请确保Python已安装并配置好环境变量
    pause
    exit /b 1
)

echo Python环境检查通过 ✓

REM 检查依赖包
echo.
echo 检查依赖包...
python -c "import playwright, neo4j, yaml, asyncio, bs4" 2>nul
if %errorlevel% neq 0 (
    echo 错误: 缺少必要的依赖包
    echo 请运行以下命令安装依赖:
    echo pip install playwright neo4j pyyaml beautifulsoup4
    pause
    exit /b 1
)

echo 依赖包检查通过 ✓

REM 检查Playwright浏览器
echo.
echo 检查Playwright浏览器...
python -c "from playwright.sync_api import sync_playwright; p = sync_playwright().start(); browser = p.chromium.launch(headless=True); browser.close(); p.stop()" 2>nul
if %errorlevel% neq 0 (
    echo 正在安装Playwright浏览器...
    python -m playwright install chromium
    if %errorlevel% neq 0 (
        echo 错误: Playwright浏览器安装失败
        pause
        exit /b 1
    )
)

echo Playwright浏览器检查通过 ✓

REM 创建必要的目录
echo.
echo 创建必要的目录...
if not exist "logs" mkdir logs
if not exist "reports" mkdir reports
if not exist "debug" mkdir debug

echo 目录创建完成 ✓

REM 运行系统
echo.
echo ========================================
echo 正在启动页面知识图谱采集系统...
echo ========================================
echo.

REM 运行主程序
python run_new_system.py %*

echo.
echo ========================================
echo 程序执行完成
echo ========================================

pause