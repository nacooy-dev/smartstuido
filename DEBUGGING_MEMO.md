# 项目调试备忘录

本文档记录了在恢复项目历史版本并进行开发调试过程中遇到的一系列问题及其最终解决方案。

**初始目标**: 从 `v1.1.1` 版本恢复代码并继续开发。

---

### 问题一：Python环境与依赖包不兼容

- **现象**: 在 `pip install -r requirements.txt` 过程中，`pandas==2.1.3` 安装失败，报错 `Preparing metadata (pyproject.toml) ... error`。
- **根本原因**: 本地开发环境使用了 **Python 3.13**，这是一个非常新的版本。而 `pandas==2.1.3` 没有为这个Python版本提供预编译的安装包（wheel），导致 `pip` 尝试从源码编译并因API不兼容而失败。项目的CI/CD配置 (`.github/workflows/build-docker.yml`) 表明其设计和测试基于 **Python 3.11**。
- **解决方案**:
  1. 使用 `brew install python@3.11` 安装了项目指定的Python版本。
  2. 删除了旧的、基于Python 3.13的虚拟环境 (`rm -rf .venv`)。
  3. 使用 `python3.11 -m venv .venv` 创建了一个全新的、干净的虚拟环境。
  4. 在新环境中重新运行 `pip install -r requirements.txt`，安装成功。

---

### 问题二：环境冲突导致 `ModuleNotFoundError`

- **现象**: 即使在激活了 `.venv` 虚拟环境后，运行 `python main.py` 依然报错 `ModuleNotFoundError: No module named 'fastapi'`。命令行提示符显示为 `(.venv) (base) ...`。
- **根本原因**: 系统中同时激活了两个Python环境：项目的 `.venv` 和 Conda 的 `(base)` 环境。Conda环境的优先级更高，导致 `python` 命令实际执行的是 `(base)` 环境中的解释器，而该解释器并未安装项目依赖。
- **解决方案**:
  1. **退出Conda环境**: 运行 `conda deactivate`，直到 `(base)` 标志从提示符中消失。
  2. **验证解释器路径**: 使用 `which python` 命令，确认其指向的是项目内部的 `./.venv/bin/python`。
  3. **终极方案**: 在无法解决`PATH`冲突时，使用解释器的绝对路径来运行程序，彻底绕过环境问题：`./.venv/bin/python main.py`。

---

### 问题三：虚拟环境损坏

- **现象**: 即便使用了绝对路径 `./.venv/bin/python main.py`，`ModuleNotFoundError` 依然存在。
- **根本原因**: 多次不成功的安装和环境切换可能已导致 `.venv` 目录内部文件结构或链接损坏。
- **解决方案**: **推倒重建**。
  1. 彻底删除损坏的虚拟环境文件夹：`rm -rf .venv`。
  2. 重复“问题一”的解决方案，创建一个全新的、纯净的虚拟环境并重新安装所有依赖。此操作最终解决了模块找不到的问题。

---

### 问题四：API响应中文乱码 (Mojibake)

- **现象**: `curl` 请求API后，返回的JSON中文字符显示为乱码，如 `鏅鸿兘浣...`。
- **根本原因**: FastAPI服务端正确地以UTF-8编码发送了响应，但客户端（终端）在显示 `curl` 的原始输出时，错误地使用了其他编码（如`latin-1`）来解读。通过 `locale` 命令检查，发现终端底层UTF-8配置是正确的。
- **解决方案**: 使用 `jq` 工具辅助解析和显示。
  - 命令：`curl -s http://localhost:8000/ | jq`
  - `jq` 作为一个专业的JSON处理器，能正确地以UTF-8解析数据流并将其格式化输出，从而验证了服务端是正常的，问题仅出在客户端的直接显示环节。

---

### 问题五：应用启动时因数据库连接失败而崩溃

- **现象**: 启动应用 `python main.py` 时，如果数据库未运行或配置不正确，应用会立即因 `mysql.connector.errors.DatabaseError: 2003 (HY000): Can't connect to MySQL server` 错误而崩溃。
- **根本原因**: `DatabaseManager` 类在模块被加载时（即应用启动时）就立即尝试创建数据库连接池。这违反了“先启动服务，后通过UI配置数据库”的设计意图。
- **解决方案**: **延迟初始化 (Lazy Initialization)**。
  1. **重构 `DatabaseManager`**: 移除 `__init__` 方法中创建连接池的逻辑。
  2. **引入 `@property`**: 创建一个名为 `pool` 的属性 (`@property def pool(self): ...`)。
  3. **延迟创建**: 只有当代码**第一次**访问 `db_manager.pool` 属性时，才会实际执行创建连接池的代码。
  4. **依赖注入改造**: 创建了一个FastAPI依赖项 `get_db_connection`，所有需要数据库的API端点都通过它来获取连接。这个依赖项在内部访问 `db_manager.pool`，从而在第一个相关API被调用时触发连接池的创建。

---

## 最终状态

- **分支**: `feature/v1.2.0-stable-startup`
- **基础版本**: `v1.2.0`
- **核心修复**: 应用了数据库连接池的延迟初始化方案，解决了启动崩溃问题，并重构了数据库连接获取方式，提升了应用的健壮性和性能。
- **结论**: 当前分支是一个功能基于`v1.2.0`且启动稳定的可用版本，适合在此基础上继续进行新功能的开发。