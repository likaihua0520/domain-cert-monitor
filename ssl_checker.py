#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import logging
import re
import subprocess
from datetime import datetime
import time
import requests


class SSLChecker:
    def __init__(self, domains, owners, warn_days=45, critical_days=15, notify_normal=False):
        self.domains = domains
        self.owners = owners  # 值可以是手机号或钉钉号
        self.warn_days = warn_days
        self.critical_days = critical_days
        self.notify_normal = notify_normal
        self.ip_mapping = {}  # Optional: domain to IP mapping
        self.max_retries = 3  # 最大重试次数
        self.retry_delay = 2  # 重试延迟(秒)
        logging.basicConfig(
            level=logging.INFO,
            format='%(asctime)s - %(levelname)s: %(message)s',
            handlers=[
                logging.StreamHandler(),
                logging.FileHandler('ssl_check.log')
            ]
        )

    def add_ip_mapping(self, domain_ip_map):
        """Add domain to IP mapping for forced resolution"""
        self.ip_mapping.update(domain_ip_map)

    def check_cert(self, domain):
        """执行证书检查（带重试功能）"""
        check_time = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        
        for attempt in range(1, self.max_retries + 1):
            try:
                # Build curl command based on whether we have an IP mapping
                if domain in self.ip_mapping:
                    ip = self.ip_mapping[domain]
                    cmd = [
                        "curl", "-Ivs", f"https://{domain}",
                        "--connect-timeout", "20",
                        "--resolve", f"{domain}:443:{ip}",
                        "2>&1"
                    ]
                    cmd = ' '.join(cmd)
                else:
                    cmd = f"curl -Ivs https://{domain} --connect-timeout 20 2>&1"
                
                output = subprocess.check_output(cmd, shell=True, timeout=40)
                output = output.decode('utf-8')
                date_patterns = [
                    r'expire date: (.+)',
                    r'notAfter=(.+?)\n',
                    r'expires?: (.+)'
                ]

                for pattern in date_patterns:
                    match = re.search(pattern, output, re.IGNORECASE)
                    if match:
                        expire_date = datetime.strptime(
                            match.group(1).strip(),
                            "%b %d %H:%M:%S %Y GMT"
                        )
                        days_left = (expire_date - datetime.now()).days
                        return {
                            'domain': domain,
                            'status': 'OK',
                            'days_left': days_left,
                            'expire_date': expire_date,
                            'output': output[:200],
                            'check_time': check_time,
                            'attempts': attempt  # 记录尝试次数
                        }

                return {
                    'domain': domain,
                    'status': 'ERROR',
                    'message': "无法解析证书过期日期",
                    'output': output[:200],
                    'check_time': check_time,
                    'attempts': attempt
                }

            except subprocess.CalledProcessError as e:
                error = e.output.decode().strip()
                if attempt < self.max_retries:
                    logging.warning(f"{domain} 检查失败 (尝试 {attempt}/{self.max_retries}): {self._parse_curl_error(error)}")
                    time.sleep(self.retry_delay)
                    continue
                
                return {
                    'domain': domain,
                    'status': 'ERROR',
                    'message': self._parse_curl_error(error),
                    'output': error[:200],
                    'check_time': check_time,
                    'attempts': attempt
                }

            except Exception as e:
                if attempt < self.max_retries:
                    logging.warning(f"{domain} 检查异常 (尝试 {attempt}/{self.max_retries}): {str(e)}")
                    time.sleep(self.retry_delay)
                    continue
                
                return {
                    'domain': domain,
                    'status': 'ERROR',
                    'message': f"检查异常: {str(e)}",
                    'check_time': check_time,
                    'attempts': attempt
                }

    def _parse_curl_error(self, error):
        """解析curl错误"""
        if "SSL certificate problem" in error:
            return "SSL证书验证失败"
        elif "Could not resolve host" in error:
            return "DNS解析失败"
        elif "Connection timed out" in error:
            return "连接超时"
        return f"命令执行失败: {error.splitlines()[-1][:100]}"

    def _is_dingtalk_id(self, user_id):
        """判断是否是钉钉号"""
        if not user_id:
            return False
        # 钉钉号通常是字母数字组合，不是纯数字
        return not str(user_id).isdigit()

    def _build_notification(self, result):
        """构建通知内容"""
        send_time = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        domain_link = f"[{result['domain']}](https://{result['domain']})"
        
        # 添加重试信息到通知
        attempts_info = f" (尝试 {result.get('attempts', 1)}/{self.max_retries})" if result.get('attempts', 1) > 1 else ""
        
        if result['status'] != 'OK':
            return {
                'title': "❗ 证书检查失败",
                'message': f"""**域名**: {domain_link}  
**检查时间**: {result['check_time']}  
**发送时间**: {send_time}  
**尝试次数**: {attempts_info.strip()}  
**错误**: {result['message']}  
**详情**: {result.get('output', '无')}""",
                'is_critical': False,
                'should_at': False,
                'should_send': True
            }
        
        days_left = result['days_left']
        expire_date = result['expire_date'].strftime('%Y-%m-%d')
        
        if days_left < 0:
            return {
                'title': "❌ 证书已过期",
                'message': f"""**域名**: {domain_link}  
**检查时间**: {result['check_time']}  
**发送时间**: {send_time}  
**尝试次数**: {attempts_info.strip()}  
**过期日期**: {expire_date}  
**状态**: 证书已过期！""",
                'is_critical': True,
                'should_at': True,
                'should_send': True
            }
        elif days_left < self.critical_days:
            return {
                'title': "⚠️ 证书紧急告警",
                'message': f"""**域名**: {domain_link}  
**检查时间**: {result['check_time']}  
**发送时间**: {send_time}  
**尝试次数**: {attempts_info.strip()}  
**过期日期**: {expire_date}  
**状态**: 证书将在{days_left}天后过期！""",
                'is_critical': True,
                'should_at': True,
                'should_send': True
            }
        elif days_left < self.warn_days:
            return {
                'title': "ℹ️ 证书提醒",
                'message': f"""**域名**: {domain_link}  
**检查时间**: {result['check_time']}  
**发送时间**: {send_time}  
**尝试次数**: {attempts_info.strip()}  
**过期日期**: {expire_date}  
**状态**: 证书将在{days_left}天后过期""",
                'is_critical': False,
                'should_at': True,
                'should_send': True
            }
        else:
            return {
                'title': "✅ 证书正常",
                'message': f"""**域名**: {domain_link}  
**检查时间**: {result['check_time']}  
**发送时间**: {send_time}  
**尝试次数**: {attempts_info.strip()}  
**过期日期**: {expire_date}  
**状态**: 证书有效（剩余{days_left}天）""",
                'is_critical': False,
                'should_at': False,
                'should_send': self.notify_normal
            }

    def send_notification(self, result):
        """发送通知，支持钉钉号和手机号"""
        notification = self._build_notification(result)
        if not notification['should_send']:
            logging.info(f"[通知跳过] {result['domain']} 状态正常且配置为不通知")
            return True
        
        webhook = "https://oapi.dingtalk.com/robot/send?access_token=xxxx"
        owner = self.owners.get(result['domain'], "")
        is_dingtalk_id = self._is_dingtalk_id(owner)
        # 构建@文本
        at_text = f"@{owner}" if (owner and notification['should_at']) else ""
        full_message = f"{notification['message']}\n\n{at_text}"
        # 准备payload
        payload = {
            "msgtype": "markdown",
            "markdown": {
                "title": notification['title'],
                "text": f"### {notification['title']}\n{full_message}"
            },
            "at": {
                "isAtAll": False
            }
        }
        # 根据ID类型设置不同的@方式
        if owner and notification['should_at']:
            if is_dingtalk_id:
                payload["at"]["atDingtalkIds"] = [owner]
                logging.info(f"使用钉钉号@: {owner}")
            else:
                payload["at"]["atMobiles"] = [owner]
                logging.info(f"使用手机号@: {owner}")
                
        for attempt in range(3):
            try:
                resp = requests.post(webhook, json=payload, timeout=10)
                if resp.json().get('errcode') == 0:
                    log_msg = f"[通知成功] {result['domain']}"
                    if owner and notification['should_at']:
                        log_msg += f" @{owner}({'钉钉号' if is_dingtalk_id else '手机号'})"
                    logging.info(log_msg)
                    return True
                logging.warning(f"[通知异常] {result['domain']} API返回: {resp.text}")
            except Exception as e:
                logging.warning(f"[通知失败] {result['domain']} 尝试{attempt + 1}: {str(e)}")
            time.sleep(2)
        logging.error(f"[最终失败] {result['domain']}通知未送达")
        return False

    def run_checks(self):
        """执行所有检查"""
        logging.info(f"开始SSL证书检查（共{len(self.domains)}个域名）")
        for domain in self.domains:
            result = self.check_cert(domain)
            log_msg = f"{domain}: "
            if result['status'] == 'OK':
                log_msg += f"剩余{result['days_left']}天 (过期时间: {result['expire_date'].strftime('%Y-%m-%d %H:%M:%S')})"
            else:
                log_msg += f"检查失败 - {result['message']}"
            log_msg += f" | 检查时间: {result['check_time']}"
            log_msg += f" | 尝试次数: {result.get('attempts', 1)}/{self.max_retries}"
            
            if result['status'] == 'OK':
                logging.info(log_msg)
            else:
                logging.error(log_msg)
                
            self.send_notification(result)
            time.sleep(1)
        logging.info(f"所有域名检查完成 | 结束时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")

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

    DOMAIN_IP_MAP = {
        "www.xxx.com": "47.xx.xxx.251",
        "xxx.pk": "47.xxx.xx.1xx",
        "xxx.pk": "47.xxx.xxx.1xxx"
    }

    checker = SSLChecker(
        domains=DOMAINS,
        owners=OWNERS,
        warn_days=30,
        critical_days=15,
        notify_normal=False
    )

    # Add IP mappings if any
    if DOMAIN_IP_MAP:
        checker.add_ip_mapping(DOMAIN_IP_MAP)
    checker.run_checks()