# 上传到 GitHub 指南

## 一、在本地完成首次提交

在项目根目录打开终端，执行：

```bash
# 添加所有文件
git add .

# 首次提交
git commit -m "feat: 阿瓦隆 H5 裁判完整版"
```

## 二、在 GitHub 创建仓库

1. 登录 https://github.com
2. 点击右上角 **+** → **New repository**
3. 填写：
   - **Repository name**：`AvalonH5Game`（或自定义）
   - **Description**：阿瓦隆线上裁判 H5 游戏
   - 选择 **Public**
   - **不要**勾选 "Add a README file"（本地已有）
4. 点击 **Create repository**

## 三、关联并推送

创建后，GitHub 会显示命令。在项目目录执行：

```bash
# 添加远程仓库（将 YOUR_USERNAME 换成你的 GitHub 用户名）
git remote add origin https://github.com/YOUR_USERNAME/AvalonH5Game.git

# 推送到 main 分支（若 GitHub 默认是 main）
git branch -M main
git push -u origin main
```

若使用 SSH：

```bash
git remote add origin git@github.com:YOUR_USERNAME/AvalonH5Game.git
git branch -M main
git push -u origin main
```

## 四、常见问题

**Q: 提示需要登录？**  
A: 使用 HTTPS 时，GitHub 已不支持密码，需用 **Personal Access Token** 或 **GitHub CLI** 认证。

**Q: 如何生成 Token？**  
A: GitHub → Settings → Developer settings → Personal access tokens → Generate new token，勾选 `repo` 权限。

**Q: 已有 master 分支？**  
A: 可跳过 `git branch -M main`，直接 `git push -u origin master`。
