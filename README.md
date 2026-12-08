# Earn to Die · 手机横屏 H5

游戏地址：<https://hellotommy1996-commits.github.io/games/>

保留现有 Unity 玩法、资源、网页标题与触控逻辑。手机横屏打开后点“开始加载”，准备好后点“进入游戏”开启声音。左侧调整车身，右侧 GAS 油门、BOOST 加速，支持多指同时操作；电脑可使用原键盘操作。

驾驶时转成竖屏会暂停，回到横屏后点 Resume 继续。存档保存在当前浏览器及网址中；更换浏览器或网址会使用独立存档。

## 发布结构

- `site/`：已验证的静态网页、UnityLoader 与原始 gzip `.unityweb` 产物。
- `scripts/prepare_pages.py`：仅使用 Python 标准库的 Pages 构建脚本。
- `tests/`：构建、gzip 完整性、文件头、子路径及源文件不变性测试。
- `_public/`：构建生成的最终站点，已忽略，不提交 Git。
- `.github/workflows/pages.yml`：测试、构建并部署 `_public/`。

GitHub Pages 不提供为这些 `.unityweb` 文件单独配置 `Content-Encoding: gzip` 的入口。构建脚本完整解压并校验 gzip 后，生成普通静态文件，并只改写最终 `Build/WebGL.json` 的三个 URL：

| 配置字段 | 发布文件 |
| --- | --- |
| `dataUrl` | `Build/WebGL.data` |
| `wasmCodeUrl` | `Build/WebGL.wasm` |
| `wasmFrameworkUrl` | `Build/WebGL.framework.js` |

JSON 内使用裸文件名，由 UnityLoader 相对 `Build/WebGL.json` 解析。网页、CSS、JavaScript、加载器路径均保持相对路径，支持 `/games/` 项目站点。最终目录包含 `.nojekyll`，不需要自定义响应头或运行时 CDN。

仓库保留约 63 MB 的压缩输入。最大的单文件约 56 MB，可能触发 GitHub 的 50 MiB 提示，但所有文件均小于 100 MiB；此站点不使用 Git LFS。

## 本地构建与预览

需要 Python 3.11 或更新版本，无第三方 Python 依赖。在仓库根目录运行：

```sh
python -m unittest discover -s tests -v
python scripts/prepare_pages.py
python -m http.server 8080 --bind 127.0.0.1 --directory _public
```

打开 <http://127.0.0.1:8080/>。使用 HTTP 服务预览，浏览器直接打开 `file://` 文件无法正常加载 Unity。

也可指定独立的源目录和输出目录：

```sh
python scripts/prepare_pages.py --source site --output _public
```

脚本按清单输出游戏所需的九个文件，不发布 README、测试记录或其他附带文件。源目录只读；gzip 截断、CRC 错误或资源文件头不符会使构建失败。新构建通过后才替换已有输出，避免发布半成品；脚本会拒绝源与输出重叠以及覆盖未经识别的目录。

## GitHub Pages

仓库 Pages 的构建来源使用 **GitHub Actions**。推送到 `main` 或手动运行 **Deploy Earn to Die to GitHub Pages**，工作流会先测试，再构建和上传 `_public/`，最后部署到上面的游戏地址。

部署步骤依据 GitHub 官方 [静态站点工作流模板](https://github.com/actions/starter-workflows/blob/main/pages/static.yml)，Python 设置依据 [setup-python 官方说明](https://github.com/actions/setup-python)。上传动作 `upload-pages-artifact@v3` 保留生成目录内的 `.nojekyll`。

构建验证覆盖 gzip 全量解压、WebAssembly/UnityWebData 头、三个 URL 的改写、仓库子路径、原网页和输入文件不变性，以及损坏输入时不替换成功产物。实体 Android/iPhone、微信内置浏览器和低内存设备仍需实机验证。
