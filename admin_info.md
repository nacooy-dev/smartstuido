# 管理员登录信息

## 访问地址
- 管理员登录页面: http://localhost:8000/admin/login
- 管理员仪表板: http://localhost:8000/admin/

## 登录凭据
- **用户名**: `admin`
- **密码**: `admin123`

## 功能页面
- 配置界面: http://localhost:8000/admin/config
- Dify测试页面: http://localhost:8000/admin/dify-test
- 系统健康检查: http://localhost:8000/admin/health

## 注意事项
1. 确保服务正在运行 (python main.py)
2. 如果登录失败，会重定向到 `/admin/login?error=1`
3. 会话有效期为1小时
4. 可以通过 `/admin/logout` 退出登录

## 测试命令
```bash
# 测试管理员登录
python test_admin_login.py

# 调试登录配置
python debug_admin_login.py
```