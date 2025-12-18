# SSL Certificate Monitor

一个用于监控 SSL 证书过期状态的 Python 脚本，支持通过钉钉机器人发送告警通知。支持在普通服务器和 Serverless 平台上运行。

## 🚀 功能特性

| 功能 | 描述 |
|------|------|
| 🔍 **自动证书检查** | 使用 curl 检查 SSL 证书过期时间 |
| 🔄 **智能重试机制** | 支持失败自动重试（默认3次） |
| 📱 **多方式通知** | 支持钉钉号和手机号两种@方式 |
| ⚠️ **分级告警** | 根据证书剩余天数发送不同级别告警 |
| 🎯 **灵活配置** | 支持域名到 IP 的强制解析 |
| 📊 **详细日志** | 控制台输出 + 文件日志记录 |
| ☁️ **多平台支持** | 支持普通服务器和 Serverless 平台 |

## 📋 告警级别

| 状态 | 剩余天数 | 告警级别 | 通知方式 | 是否需要@ |
|------|----------|----------|----------|-----------|
| ✅ 正常 | ≥45天 | 信息 | 可选通知 | 否 |
| ℹ️ 提醒 | 15-44天 | 警告 | 发送通知 | 是 |
| ⚠️ 紧急 | 1-14天 | 严重 | 发送通知 | 是 |
| ❌ 过期 | ≤0天 | 紧急 | 发送通知 | 是 |
| ❗ 检查失败 | - | 错误 | 发送通知 | 否 |

*默认阈值：警告45天，严重15天*

## 🛠️ 安装部署

### 环境要求

- Python 3.6+
- curl 命令工具
- 网络访问权限（访问目标域名和钉钉API）

### 安装依赖

```bash
pip install requests
```

### 钉钉机器人配置

1. **创建钉钉机器人**
   - 打开钉钉群 → 群设置 → 智能群助手 → 添加机器人 → 自定义机器人

2. **安全设置**（三选一）
   - 自定义关键词：添加"证书"
   - IP地址段：添加服务器公网IP
   - 签名校验：启用并记录签名密钥

3. **获取Webhook**
   ```bash
   https://oapi.dingtalk.com/robot/send?access_token=xxxxxxxx
   ```

## ⚙️ 配置说明

### 🖥️ 在普通服务器上运行的配置修改

当在普通服务器上运行时，**必须**进行以下修改：

#### 1. 修改脚本执行入口

**找到脚本末尾的这部分代码**（大约在最后30行）：

```python
def handler(event, context):
    # 配置示例 - 值可以是手机号或钉钉号
    DOMAINS = [
        "www.xxx.com",
        "www.xxx.com"
    ]

    OWNERS = {
        "www.xxx.com": "1xxxxxx4",
        "www.xxx.com": "1xxxx3"
    }
    
    # ... 其他配置和运行代码 ...
```

**修改为**：

```python
def main():
    """主函数 - 用于普通服务器直接运行"""
    # ============ 【必须修改】域名列表 ============
    DOMAINS = [
        "www.your-domain.com",       # 改为你的域名1
        "api.your-domain.com",       # 改为你的域名2
        "blog.your-domain.com"       # 改为你的域名3
    ]

    # ============ 【必须修改】负责人映射 ============
    OWNERS = {
        "www.your-domain.com": "13888888888",    # 负责人手机号
        "api.your-domain.com": "zhangsan",       # 负责人钉钉号
        "blog.your-domain.com": "13999999999"    # 另一个负责人手机号
    }

    # ============ 【可选】强制域名解析 ============
    DOMAIN_IP_MAP = {
        # 如果某些域名需要强制解析到特定IP
        # "www.your-domain.com": "1.2.3.4",
        # "api.your-domain.com": "5.6.7.8"
    }

    # ============ 创建检查器实例 ============
    checker = SSLChecker(
        domains=DOMAINS,
        owners=OWNERS,
        warn_days=30,          # 警告天数（可根据需要调整）
        critical_days=15,      # 紧急告警天数
        notify_normal=False    # 证书正常时不发送通知
    )

    # 添加IP映射（如果有）
    if DOMAIN_IP_MAP:
        checker.add_ip_mapping(DOMAIN_IP_MAP)
    
    # 执行检查
    checker.run_checks()

# ============ 【必须添加】主程序入口 ============
if __name__ == "__main__":
    main()
```

#### 2. 修改钉钉Webhook地址

**找到第160行左右的send_notification方法中的这行代码**：

```python
webhook = "https://oapi.dingtalk.com/robot/send?access_token=xxxx"
```

**修改为你自己的钉钉机器人Webhook**：

```python
webhook = "https://oapi.dingtalk.com/robot/send?access_token=你的实际token"
```

#### 3. 修改日志文件路径（可选）

如果需要修改日志文件位置，找到第20行左右：

```python
logging.FileHandler('ssl_check.log')  # 默认在当前目录
```

修改为：
```python
logging.FileHandler('/var/log/ssl_check.log')  # Linux系统推荐
# 或
logging.FileHandler('C:\\logs\\ssl_check.log')  # Windows系统
```

### 在Serverless平台运行

如果要在函数计算等Serverless平台运行，保持原来的`handler`函数不变，直接在平台配置中设置入口函数为`handler`即可。

### 配置参数详解

| 参数 | 类型 | 默认值 | 说明 | 是否必须修改 |
|------|------|--------|------|--------------|
| `DOMAINS` | List[str] | 示例值 | 要检查的域名列表 | **是** |
| `OWNERS` | Dict[str, str] | 示例值 | 域名-负责人映射表 | **是** |
| `DOMAIN_IP_MAP` | Dict[str, str] | 空 | 强制域名解析映射 | 否 |
| `warn_days` | int | 45 | 警告阈值（剩余天数） | 否 |
| `critical_days` | int | 15 | 严重告警阈值 | 否 |
| `notify_normal` | bool | False | 证书正常时是否通知 | 否 |
| `webhook` | str | 示例值 | 钉钉机器人Webhook | **是** |

### 负责人标识说明

- **手机号**: 纯数字字符串，如 `"13800138000"`
- **钉钉号**: 字母数字组合，如 `"dingtalk123"`、`"zhangsan01"`

脚本会自动识别ID类型并采用正确的@方式。

## 🚀 使用方法

### 在普通服务器上运行

#### 1. 配置修改步骤总结
1. **修改执行入口**: 将 `handler` 函数改为 `main` 函数
2. **修改域名配置**: 更新 `DOMAINS` 列表为你要监控的域名
3. **修改负责人配置**: 更新 `OWNERS` 映射表
4. **修改钉钉Webhook**: 更新第160行的token
5. **添加执行入口**: 在文件末尾添加 `if __name__ == "__main__": main()`

#### 2. 执行检查
```bash
# 第一次运行需要添加执行权限
chmod +x ssl_checker.py

# 执行检查
python ssl_checker.py

# 或直接运行
./ssl_checker.py
```

#### 3. 设置定时任务（推荐）

使用 crontab 设置自动检查：

```bash
# 编辑当前用户的定时任务
crontab -e

# 添加以下配置（根据实际情况修改路径）：
# 每天上午9点检查一次
0 9 * * * /usr/bin/python3 /opt/scripts/ssl_checker.py >> /var/log/ssl_check.log 2>&1

# 每6小时检查一次
0 */6 * * * /usr/bin/python3 /opt/scripts/ssl_checker.py >> /var/log/ssl_check.log 2>&1
```

### 在Serverless平台运行

如果要在函数计算等平台运行，不需要修改执行入口，直接使用原始的 `handler` 函数。

## 📊 测试验证

配置修改后，建议先进行测试：

### 1. 测试脚本是否能运行
```bash
python ssl_checker.py --help
# 或
python ssl_checker.py
```

### 2. 测试单个域名检查
可以在脚本中添加临时测试代码：
```python
# 在 main() 函数中添加测试
def main():
    # ... 原有配置 ...
    
    # 测试单个域名
    test_result = checker.check_cert("www.your-domain.com")
    print(f"测试结果: {test_result}")
    
    # 或者测试所有域名
    checker.run_checks()
```

### 3. 测试钉钉通知
可以临时修改配置，设置 `notify_normal=True`，看是否能收到正常状态的通知。

## 🔧 常见配置问题

### Q1: 执行时报错 "NameError: name 'handler' is not defined"
**原因**: 没有正确修改执行入口
**解决**: 确保已经添加了 `if __name__ == "__main__": main()` 并且在前面定义了 `main()` 函数

### Q2: 收不到钉钉通知
**原因**: Webhook配置错误或安全策略限制
**解决**:
1. 检查第160行的webhook地址是否正确
2. 检查钉钉机器人的安全设置（关键词/IP白名单）
3. 查看脚本日志是否有发送失败的记录

### Q3: 证书检查失败
**原因**: 域名无法访问或网络问题
**解决**:
1. 确认域名是否可访问：`curl -I https://your-domain.com`
2. 检查防火墙设置
3. 尝试使用 `DOMAIN_IP_MAP` 强制解析

### Q4: 权限问题
**原因**: 脚本没有执行权限
**解决**:
```bash
chmod +x ssl_checker.py
# 或
chmod 755 ssl_checker.py
```

## 📁 文件结构

```
ssl_checker.py              # 主脚本文件（需要修改配置）
ssl_check.log              # 日志文件（自动生成）
README.md                  # 使用说明文档
```

## ⚠️ 安全提醒

1. **不要提交敏感信息**: 修改后的脚本如果包含真实token，不要上传到公开仓库
2. **使用环境变量**: 生产环境建议将token等敏感信息改为环境变量
3. **定期更新**: 定期检查并更新证书监控配置

## 📄 快速配置清单

在服务器上部署前，检查以下项目：

- [ ] 修改了执行入口（handler → main）
- [ ] 更新了DOMAINS列表
- [ ] 更新了OWNERS映射
- [ ] 更新了钉钉Webhook token
- [ ] 添加了 `if __name__ == "__main__": main()`
- [ ] 测试脚本可以正常运行
- [ ] 测试钉钉通知可以收到
- [ ] 设置了定时任务（可选）

---

**最后更新**: 2024年1月15日  
**版本**: v1.0.0  