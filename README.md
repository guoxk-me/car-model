# Car Model · 汽车建模工程

这里维护各车型的 Blender 工程和网页模型。当前收录小米 YU7。前端仓库 [car-web](https://github.com/guoxk-me/car-web) 通过 Git 子模块读取已提交的 `assets/yu7.glb`。只开发前端时，无需安装 Blender 或运行本仓库的构建命令。

## 获取建模工程

```sh
git clone https://github.com/guoxk-me/car-model.git
cd car-model
```

直接查看模型可打开 [Blender 工程](xiaomi-yu7.blend)，或下载 [网页模型](assets/yu7.glb)。运行交互配置器请参考 [前端启动说明](https://github.com/guoxk-me/car-web#本地启动)。

## 修改小米 YU7 模型

1. 用 Blender 打开 `xiaomi-yu7.blend`。五个场景共用车身和座舱部件。编辑完成后切回第 01 个整车场景再保存。
2. 在本仓库根目录安装工具依赖，重新导出并校验模型。以下命令适用于 macOS 的默认安装位置。

   ```sh
   npm ci
   BLENDER=/Applications/Blender.app/Contents/MacOS/Blender npm run build
   ```

   如果终端能直接运行 `blender`，可使用 `npm run build`。本项目在 Blender 5.3.1 和 Node.js 26 下验证。

3. 检查网页的外观、内饰和空间视图。将建模改动与更新后的 `assets/yu7.glb` 一起提交，再在前端仓库更新子模块所指向的提交。

`yu7.py` 是生成初始工程的脚本。直接运行会重写同目录的 `xiaomi-yu7.blend`，如有手工调整请先保留副本。常规构建直接读取保存的工程。

## 导出流程

- `tools/export-yu7.py` 按材质和场景合并网格，跳过摄影棚、相机和灯光。
- `tools/bake-occlusion.py` 计算静态顶点遮蔽，让座椅缝隙和轮毂等细节保留明暗。
- `tools/optimize.mjs` 压缩模型，解码后检查场景、材质名称和 glTF 数据。构建产物使用 Meshopt，前端需启用相应解码器。

中间文件 `assets/yu7-raw.glb` 和 `occlusion.json` 已加入忽略列表。

## 前端约定

单位为米，Y 轴向上，车头朝负 X 轴。节点的 `extras.sceneMask` 使用位标记表示所属场景，多个场景共享的部件保留对应各位。

| 场景 | 整车 | 内部空间 | 储物空间 | 去顶整车 | 驾驶台特写 |
| --- | --- | --- | --- | --- | --- |
| 掩码 | 1 | 2 | 4 | 8 | 16 |

车漆、轮毂、座椅和灯组按材质名称独立控制。调整材质名称或场景顺序时，请同步检查导出脚本和前端材质匹配逻辑。本模型为非官方展示作品，内饰及储物空间依据照片估算。
