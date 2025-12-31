# 🖼️ 客户背景图片设置指南

## 📋 需要的图片

根据客户提供的设计图，我们需要以下图片文件：

### 1. 聊天页面背景图 (`chat-background.jpg`)
- **来源**: 客户提供的第一张图片（包含对话框的那张）
- **处理**: 需要移除图片中的对话框，只保留背景和工程师角色
- **尺寸**: 建议 1920x1080 或更高分辨率
- **格式**: JPG 或 PNG
- **保存位置**: `static/images/chat-background.jpg`

### 2. 欢迎页面背景图 (`welcome-background.jpg`)
- **来源**: 客户提供的第二张图片（欢迎页面）
- **处理**: 可以直接使用，或者移除文字内容
- **尺寸**: 建议 1920x1080 或更高分辨率
- **格式**: JPG 或 PNG
- **保存位置**: `static/images/welcome-background.jpg`

## 🛠️ 图片处理步骤

### 对于聊天背景图：
1. 打开客户提供的第一张图片（包含对话框的）
2. 使用图片编辑软件（如Photoshop、GIMP等）移除对话框
3. 保留蓝色背景和右侧的工程师角色
4. 确保图片质量和分辨率
5. 保存为 `chat-background.jpg`

### 对于欢迎背景图：
1. 打开客户提供的第二张图片
2. 可以选择保留或移除文字内容
3. 确保图片适合作为网页背景
4. 保存为 `welcome-background.jpg`

## 📁 文件放置

将处理好的图片放置在以下位置：
```
static/
  images/
    chat-background.jpg      # 聊天页面背景
    welcome-background.jpg   # 欢迎页面背景
```

## 🔄 应用图片

图片放置完成后，页面会自动使用新的背景图片。如果需要调整图片显示效果，可以修改CSS中的以下属性：

- `background-size`: 控制图片缩放方式
- `background-position`: 控制图片位置
- `background-repeat`: 控制图片重复方式

## ✅ 验证效果

1. 重启服务器（如果需要）
2. 访问 `http://localhost:8000/hydro` 查看欢迎页面
3. 登录后访问聊天页面查看背景效果
4. 检查在不同屏幕尺寸下的显示效果

## 🎨 CSS调整

如果图片显示效果需要调整，可以修改以下CSS属性：

### 聊天页面背景调整 (`templates/chat_hydro.html`)
```css
body {
    background-image: url('/static/images/chat-background.jpg');
    background-size: cover;        /* 覆盖整个屏幕 */
    background-position: center;   /* 居中显示 */
    background-attachment: fixed;  /* 固定背景 */
}
```

### 欢迎页面背景调整 (`templates/welcome_hydro.html`)
```css
body::after {
    background-image: url('/static/images/welcome-background.jpg');
    background-size: cover;
    background-position: center;
}
```

## 📱 响应式考虑

确保图片在不同设备上都能正常显示：
- 桌面端：完整显示背景和角色
- 平板端：适当缩放
- 手机端：可能需要调整显示区域

## 🔧 故障排除

如果图片不显示：
1. 检查文件路径是否正确
2. 检查文件名是否匹配
3. 检查文件权限
4. 清除浏览器缓存
5. 检查控制台是否有错误信息