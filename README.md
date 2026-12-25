# 潮汐手记 · Project 3

这是用 Django 实现的个人博客。项目名为 `Blog`，应用为 `blogs`，提交版本见 `VERSION`。访客可以浏览首页、按月份归档的目录和每篇文章的全文。登录后可以发文，只有作者可以编辑原文。

## 本地运行

实测环境为 Windows、Python 3.14.4、Django 5.2.20 和 SQLite。首次安装需要联网下载依赖。请在解压后的项目根目录执行命令。

**快速体验**　Windows 双击 `start.cmd`，或运行 `python start.py`。脚本在项目目录建立 `.venv`、安装依赖、执行迁移、为本地空库生成账号和两篇演示文章。打开 <http://127.0.0.1:8000/>。保持终端开启，按 Ctrl+C 停止。再次启动会保留原有数据。

首次创建时终端会显示三个随机密码，请自行记录。管理员为“月照花玲皆似霰”，两个普通账号为“青禾”和“阿岚”。忘记密码可在激活虚拟环境后运行 `python manage.py changepassword 青禾`，将最后的名字改为目标用户名。不要把口令或数据库提交到仓库。

## 手动配置与后台录入

以下流程适合从空目录解压后复现报告的后台操作。快速体验和手动配置任选其一。

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python manage.py migrate
python manage.py setup_demo --users-only
python manage.py runserver 127.0.0.1:8000
```

在 macOS 或 Linux 下，使用 `python3 -m venv .venv` 和 `source .venv/bin/activate` 替换前两行。若 PowerShell 禁用了激活脚本，后续命令中的 `python` 可直接改成 `.\.venv\Scripts\python.exe`。

1. 用管理员登录 <http://127.0.0.1:8000/admin/>，在“个人博客 → 博文”中连续添加两篇文章。保存时会自动填入所有者。示例标题和正文见 `blogs/demo.py` 中的 `POSTS`。
2. 也可以跳过手工录入，将上面的 `setup_demo --users-only` 改成 `setup_demo`。该命令只对尚无账号或文章的空库运行，重复调用会退出，不覆盖数据。
3. 如果希望完全自定账号，请用 `python manage.py createsuperuser` 替代 `setup_demo`，再到管理后台添加两个普通用户。

## 逐项验收

| 身份 | 操作 | 核对结果 |
|---|---|---|
| 访客 | 退出登录后打开首页，再点击任一标题 | 有昵称、自我介绍、两篇带日期的文章，正文公开 |
| 访客 | 打开 `/posts/new/` 或已有文章的编辑地址 | 跳转登录页，保留原路径 |
| 青禾 | 点击“写文章”，发布《在海边等日落》 | 首页出现第三篇文章，作者为青禾 |
| 青禾 | 进入“编辑文章”，复制此时的网址，改名为《日落前的二十分钟》并保存 | 弹出保存提示，刷新后文章总数仍为三，详情地址不变 |
| 阿岚 | 在另一个浏览器会话登录，读青禾的文章，再打开复制的编辑地址 | 阅读正常，编辑收到 HTTP 403，返回文章可核对原文 |

自动验收还会提交带有效 CSRF 令牌的异账号 POST 请求，并在重新连接 SQLite 后核对主键、时间、作者和正文。

## 运行测试

在已激活的虚拟环境中运行以下命令。前两项只需项目依赖。

```text
python manage.py check
python manage.py test -v 2
```

若要重新生成报告截图，安装可选工具 Playwright，再运行浏览器验收脚本。Windows 默认调用已安装的 Edge，临时数据库和三个会话均与日常浏览器、项目数据库隔离。截图和核验记录会写到 `evidence/`，同名文件会更新。

```text
python -m pip install playwright==1.66.1
python verify_browser.py
```

未装 Edge 时可运行 `python -m playwright install chromium`，再运行 `python verify_browser.py --channel chromium`。脚本使用 Python 的断言进行核验，请保持默认解释器设置，不使用 `-O`。

## 文件与修改入口

- `Blog/settings.py` 中的 `BLOG_PROFILE` 控制首页昵称和自我介绍。页面标签在 `blogs/templates/blogs/home.html`。
- `blogs/models.py`、`forms.py`、`views.py` 分别定义文章、表单和读写权限。网页表单只包含标题及正文。
- `blogs/static/blogs/` 存放样式与原创 SVG 插画，页面不依赖外部图床或字体服务。示例文章为演示文本。
- `blogs/tests.py` 是 Django 测试，`verify_browser.py` 用真实浏览器走完后台录入、公开访问、发布、修改和拒绝修改的流程。

本项目用于本地课程演示。默认开发配置仅接受本机主机名，进程重启时随机密钥会使旧会话失效，文章保留。可通过环境变量 `DJANGO_SECRET_KEY` 设置稳定的私有密钥。请勿将开发服务器直接暴露到公网。

## 提交

将本目录里的项目文件上传至课程使用的 GitHub 仓库，保留迁移文件、依赖和 README，排除本地环境、数据库和密码。确认教师和助教可以访问对应仓库，再提交仓库链接和 PDF 报告。
