# Dreame Vacuum · 追觅扫地机器人 Home Assistant 集成

追觅扫地机器人的 Home Assistant 自定义集成，通过本地接口轮询设备状态并提供启动、暂停、回充、风速/水量设置等控制能力。

## 功能特性

- 启动、暂停、停止、回充
- 风速控制（Quiet / Standard / Strong / Turbo）
- 水量控制（Low / Medium / High）
- 电池电量与充电状态
- 清洁面积、清洁时长等实时数据
- 耗材寿命（主刷、边刷、滤网、拖布）
- 错误码、WiFi 信号强度
- 定位/寻找设备按钮
- 可配置轮询间隔（默认 5 分钟）
- 中英翻译（`en`、`zh-Hans`）

## 设备支持

- Dreame F9
- Dreame D9
- Dreame Z10 Pro
- Dreame L10 Pro
- Dreame L10s Pro
- Dreame L10s+ Pro
- Dreame L10s Ultra
- Dreame W10
- Dreame H12
- Dreame H12 Max
- 其他使用 MiIO 协议的追觅机型

## 安装

### 通过 Home Assistant Marketplace 安装（推荐，HA 2026.11+）

1. 进入 **设置 → Marketplace**
2. 右上角选择 **从链接添加**，输入仓库地址：
   `https://github.com/hahaguo/ha-dreame`
3. 添加后在该仓库卡片选择 **下载** 安装 `Dreame Vacuum` 集成（首次安装带 config flow 的集成无需重启，更新/卸载后需重启 HA）
4. 进入 **设置 → 设备与服务 → 添加集成**，搜索 **Dreame Vacuum**

> 添加自定义仓库需要 Marketplace 已连接 GitHub 账号（按界面提示授权即可）。

[![Open your Home Assistant instance and start setting up a new integration.](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=dreame)

### 手动安装

1. 将 `custom_components/dreame` 目录复制到 Home Assistant 配置目录的 `custom_components/` 下
2. 重启 Home Assistant
3. 进入 **设置 → 设备与服务 → 添加集成**，搜索 **Dreame Vacuum**

目录结构：

```
custom_components/
└── dreame/
    ├── __init__.py
    ├── button.py
    ├── config_flow.py
    ├── const.py
    ├── coordinator.py
    ├── dreame_cloud.py
    ├── entity.py
    ├── manifest.json
    ├── miio.py
    ├── options_flow.py
    ├── select.py
    ├── sensor.py
    ├── strings.json
    ├── switch.py
    ├── vacuum.py
    └── translations/
        ├── en.json
        ├── zh-CN.json
        └── zh-Hans.json
```

## 配置

添加集成时填写：

- **主机地址（Host）**：设备的局域网 IP 地址
- **令牌（Token）**：32 位十六进制令牌
- **设备名称（Device Name）**：在 Home Assistant 中显示的名称

令牌可通过以下方式获取：

- Dreame Home App 网络日志
- `miiocli discover`
- Android：`logcat` 过滤 Dreame Home App 输出
- iOS：使用网络抓包工具

集成在提交前会访问设备信息接口验证连通性；无法连接时会提示 `cannot_connect`，同一主机地址不会重复添加。

### 配置选项

添加集成后，点击集成卡片的 **配置** 可以修改轮询间隔（分钟，默认 5，范围 5–1440），保存后自动重载生效。

### 云端登录（实验性）

云端发现目前是占位实现，可能无法适用于所有账号。建议使用主机地址 + 令牌的本地方式配置。

## 服务

以下标准 `vacuum` 服务可用：

- `vacuum.start` - 开始清洁
- `vacuum.pause` - 暂停清洁
- `vacuum.stop` - 停止清洁
- `vacuum.return_to_base` - 回充
- `vacuum.set_fan_speed` - 设置风速
- `vacuum.locate` - 定位/寻找设备
- `vacuum.send_command` - 发送原始命令

## 属性

扫地机实体提供以下附加属性：

- `area` - 当前清洁面积（m²）
- `time` - 当前清洁时长（分钟）
- `total_area` - 总清洁面积（m²）
- `error_code` - 当前错误码
- `main_brush_remaining` - 主刷寿命（%）
- `side_brush_remaining` - 边刷寿命（%）
- `filter_remaining` - 滤网寿命（%）
- `mop_pad_remaining` - 拖布寿命（%）
- `dustbin_present` - 尘盒在位状态
- `mop_attached` - 拖布安装状态
- `wifi_rssi` - WiFi 信号强度
- `cleaning_days` - 累计清洁天数
- `cleaning_times` - 累计清洁次数
- `cleaning_total_area` - 累计清洁面积
- `cleaning_total_time` - 累计清洁时长

## 故障排查

### 无法连接

1. 确认扫地机与 Home Assistant 位于同一局域网
2. 检查 IP 地址是否正确
3. 确认令牌为有效的 32 位十六进制字符串
4. 部分机型可能需要在 App 中开启本地控制

### 令牌无效

固件升级后令牌可能变化，需要重新获取。

### 设备通信说明

`miio.py` 目前沿用项目的本地 HTTP JSON-RPC 约定（`POST http://<host>:54321/miio/command`），
未内置 UDP MiIO 协议；如真实设备仅支持 UDP MiIO，需要替换该模块的协议实现。

## 开发与测试

```bash
python -m pytest -q
```

测试基于 `pytest-homeassistant-custom-component`，覆盖配置流程、翻译加载、实体状态、服务调用、选项更新、卸载、迁移及断开连接降级。

## 许可

MIT License
