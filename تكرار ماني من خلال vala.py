import requests
import json
import base64
import time
import string
import random
from bs4 import BeautifulSoup
from typing import Dict, Any

class VodafoneMoneyBack:
    def __init__(self):
        self.base_url = "https://mobile.vodafone.com.eg"
        self.session = requests.Session()
        
    def generation_link(self, length):
        letters = string.ascii_lowercase
        return ''.join(random.choice(letters) for _ in range(length))
    
    def get_authorization(self, number: str, password: str) -> Dict[str, Any]:
        """دالة تسجيل دخول الأونر والحصول على التوكن"""
        try:
            url_action = f'https://web.vodafone.com.eg/auth/realms/vf-realm/protocol/openid-connect/auth?client_id' \
                         f'=website&redirect_uri=https%3A%2F%2Fweb.vodafone.com.eg%2Far%2FKClogin&state=286d1217-db14' \
                         f'-4846-86c1-9539beea01ed&response_mode=query&response_type=code&scope=openid&nonce=' \
                         f'{self.generation_link(10)}&kc_locale=en'
            response_url_action = self.session.get(url_action, timeout=10)
            soup = BeautifulSoup(response_url_action.content, 'html.parser')
            form = soup.find('form')
            if not form:
                return {"success": False, "message": "لم يتم العثور على نموذج الدخول"}
            
            get_url_action = form.get('action')
            if not get_url_action:
                return {"success": False, "message": "لم يتم العثور على رابط الدخول"}
            
            header_request = {
                'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,image/apng,*/*;q=0.8,application/signed-exchange;v=b3;q=0.9',
                'Accept-Encoding': 'gzip, deflate, br',
                'Accept-Language': 'en-GB,en;q=0.9,ar;q=0.8,ar-EG;q=0.7,en-US;q=0.6',
                'Connection': 'keep-alive',
                'Content-Type': 'application/x-www-form-urlencoded',
                'Host': 'web.vodafone.com.eg',
                'Origin': 'https://web.vodafone.com.eg',
                'Referer': url_action,
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/81.0.4044.138 Safari/537.36'
            }
            
            data = {
                'username': number,
                'password': password
            }
            
            response_login = self.session.post(get_url_action, headers=header_request, data=data, timeout=10, allow_redirects=True)
            check_login = str(response_login.url)
            
            if 'KClogin' in check_login and 'code=' in check_login:
                _code = check_login.split('code=')[1]
                if '&' in _code:
                    _code = _code.split('&')[0]
                
                header_access_token = {
                    'Accept': '*/*',
                    'Accept-Encoding': 'gzip, deflate, br',
                    'Accept-Language': 'en-GB,en;q=0.9,ar;q=0.8,ar-EG;q=0.7,en-US;q=0.6',
                    'Connection': 'keep-alive',
                    'Content-type': 'application/x-www-form-urlencoded',
                    'Host': 'web.vodafone.com.eg',
                    'Origin': 'https://web.vodafone.com.eg',
                    'Referer': 'https://web.vodafone.com.eg/ar/KClogin',
                    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/81.0.4044.138 Safari/537.36'
                }
                
                data_access_token = {
                    'code': _code,
                    'grant_type': 'authorization_code',
                    'client_id': 'website',
                    'redirect_uri': 'https://web.vodafone.com.eg/ar/KClogin'
                }
                
                token_response = self.session.post(
                    'https://web.vodafone.com.eg/auth/realms/vf-realm/protocol/openid-connect/token',
                    headers=header_access_token, data=data_access_token, timeout=10
                )
                
                if token_response.status_code == 200:
                    jwt_data = token_response.json()
                    access_token = jwt_data.get('access_token')
                    if access_token:
                        # فحص التوكن
                        try:
                            parts = access_token.split('.')
                            if len(parts) >= 2:
                                payload = parts[1]
                                padding = 4 - len(payload) % 4
                                if padding != 4:
                                    payload += "=" * padding
                                decoded_payload = base64.b64decode(payload).decode('utf-8')
                                payload_data = json.loads(decoded_payload)
                                msisdn = payload_data.get('preferred_username', '')
                                print(f"✅ رقم الهاتف في التوكن: {msisdn}")
                        except:
                            pass
                        
                        return {
                            "success": True,
                            "access_token": access_token,
                            "token_type": jwt_data.get('token_type', 'Bearer'),
                            "full_token": "Bearer " + access_token,
                            "decoded_msisdn": msisdn if 'msisdn' in locals() else ""
                        }
                
                return {"success": False, "message": f"فشل الحصول على التوكن: {token_response.status_code}"}
            else:
                return {"success": False, "message": "الرقم أو كلمة المرور غير صحيحة"}
                
        except Exception as e:
            return {"success": False, "message": f"خطأ في التسجيل: {str(e)}"}
    
    def request_money_back(self, phone_number: str, access_token: str, encrypted_product_id: str) -> Dict[str, Any]:
        """طلب استرداد الباقة"""
        url = f"{self.base_url}/services/dxl/pom/productOrder"
        
        print(f"\n📱 الرقم المستخدم: {phone_number}")
        print(f"🔐 ID الباقة (أول 50 حرف): {encrypted_product_id[:50]}...")
        
        payload = {
            "channel": {
                "name": "internet"
            },
            "orderItem": [
                {
                    "action": "add",
                    "product": {
                        "characteristic": [
                            {
                                "name": "WorkflowName",
                                "value": "SelfRefund"
                            },
                            {
                                "name": "EncProductID",
                                "value": encrypted_product_id
                            },
                            {
                                "name": "ActionID",
                                "value": "10"
                            }
                        ],
                        "relatedParty": [
                            {
                                "id": phone_number,  # استخدام الرقم كما هو
                                "name": "MSISDN",
                                "role": "Subscriber"
                            }
                        ]
                    },
                    "eCode": 0
                }
            ],
            "@type": "MoneyBack"
        }
        
        headers = {
            'User-Agent': "okhttp/4.12.0",
            'Connection': "Keep-Alive",
            'Accept': "application/json",
            'Accept-Encoding': "gzip",
            'Content-Type': "application/json",
            'api-host': "ProductOrderingManagement",
            'useCase': "MONEYBACK",
            'Authorization': f"Bearer {access_token}",
            'api-version': "v2",
            'device-id': "b26ba335813fad21",
            'x-agent-operatingsystem': "15",
            'clientId': "AnaVodafoneAndroid",
            'x-agent-device': "Samsung SM-A165F",
            'x-agent-version': "2025.11.1",
            'x-agent-build': "1063",
            'msisdn': phone_number,  # استخدام الرقم كما هو
            'Accept-Language': "ar"
        }
        
        try:
            print("🚀 جاري إرسال طلب استرداد الباقة...")
            response = self.session.post(url, json=payload, headers=headers, timeout=30)
            
            print(f"📊 كود حالة الطلب: {response.status_code}")
            
            result = {
                "status_code": response.status_code,
                "success": response.status_code == 201,
                "response_text": response.text
            }
            
            # محاولة تحليل JSON
            try:
                result["data"] = response.json()
            except:
                result["data"] = None
                
            return result
            
        except requests.exceptions.RequestException as e:
            print(f"❌ خطأ في الاتصال: {str(e)}")
            return {
                "success": False,
                "message": f"خطأ في الاتصال: {str(e)}",
                "status_code": 0
            }
    
    def display_result(self, result: Dict[str, Any]):
        """عرض نتيجة العملية"""
        print("\n" + "=" * 60)
        print("📋 نتيجة العملية:")
        print("=" * 60)
        
        status_code = result.get('status_code', 0)
        
        status_messages = {
            201: "✅ تم استرداد الباقة بنجاح!",
            200: "✅ الطلب ناجح",
            400: "❌ طلب غير صحيح",
            401: "❌ غير مصرح",
            403: "❌ ممنوع",
            404: "❌ غير موجود",
            409: "❌ تعارض - الباقة مستخدمة",
            500: "❌ خطأ في الخادم"
        }
        
        print(f"📊 كود الحالة: {status_code}")
        
        if status_code in status_messages:
            print(status_messages[status_code])
        elif 200 <= status_code < 300:
            print("✅ الطلب ناجح")
        else:
            print(f"⚠️  حالة غير متوقعة: {status_code}")
        
        if result.get('response_text'):
            print(f"\n📄 الرد من الخادم:")
            print("-" * 40)
            print(result['response_text'][:300])
        print("=" * 60)
    
    def test_alternative_api(self, phone_number: str, access_token: str, encrypted_product_id: str):
        """تجربة API بديل"""
        print("\n" + "=" * 60)
        print("🧪 تجربة API بديل...")
        print("=" * 60)
        
        url = "https://web.vodafone.com.eg/services/dxl/pom/productOrder"
        
        payload = {
            "channel": {
                "name": "internet"
            },
            "orderItem": [
                {
                    "action": "add",
                    "product": {
                        "characteristic": [
                            {
                                "name": "WorkflowName",
                                "value": "SelfRefund"
                            },
                            {
                                "name": "EncProductID",
                                "value": encrypted_product_id
                            },
                            {
                                "name": "ActionID",
                                "value": "10"
                            }
                        ],
                        "relatedParty": [
                            {
                                "id": phone_number,
                                "name": "MSISDN",
                                "role": "Subscriber"
                            }
                        ]
                    },
                    "eCode": 0
                }
            ],
            "@type": "MoneyBack"
        }
        
        headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'Accept': 'application/json',
            'Accept-Language': 'ar',
            'Accept-Encoding': 'gzip, deflate, br',
            'Authorization': f'Bearer {access_token}',
            'Content-Type': 'application/json',
            'msisdn': phone_number,
            'channel': 'WEB'
        }
        
        try:
            response = requests.post(url, json=payload, headers=headers, timeout=30)
            print(f"كود الحالة: {response.status_code}")
            print(f"الرد: {response.text[:200]}")
            return response
        except Exception as e:
            print(f"خطأ: {e}")
            return None
    
    def check_account_eligibility(self, phone_number: str, access_token: str):
        """التحقق من أهلية الحساب"""
        print("\n" + "=" * 60)
        print("🔍 التحقق من أهلية الحساب...")
        print("=" * 60)
        
        try:
            # محاولة الحصول على معلومات الحساب
            url = "https://web.vodafone.com.eg/services/dxl/customer/account"
            headers = {
                'Authorization': f'Bearer {access_token}',
                'Accept': 'application/json',
                'msisdn': phone_number
            }
            
            response = requests.get(url, headers=headers, timeout=10)
            print(f"كود حالة معلومات الحساب: {response.status_code}")
            
            if response.status_code == 200:
                data = response.json()
                print(f"✅ نوع الحساب: {data.get('customerType', 'غير معروف')}")
                print(f"✅ حالة الحساب: {data.get('status', 'غير معروف')}")
                return True
            else:
                print(f"❌ لا يمكن التحقق من الحساب")
                return False
                
        except Exception as e:
            print(f"❌ خطأ في التحقق: {e}")
            return False
    
    def get_encrypted_id_from_user(self):
        """الحصول على Encrypted ID من المستخدم"""
        print("\n" + "=" * 60)
        print("🔐 أدخل Encrypted Product ID:")
        print("=" * 60)
        print("1. استخدم الافتراضي")
        print("2. أدخل ID جديد")
        print("=" * 60)
        
        choice = input("\nاختر الخيار (1/2): ").strip()
        
        default_id = "TNrT1Fjb0CC9XJdh1/ziqqvRL78Wd9qkveyRa2Swca9Ofo6SMxf/ea/vD4lQzPJ6jKVrrDh0w+cNM3rVfs1nPUaInICVhIOrII7kbnWP7SOXamOYIqLILiqK8f8Uj13NHhW9DrSm4VcH1g0XFLMxpwEgmpEuD2Pn3LHKDQkSt2h3k3qg9vQtTRzfmEtxAJUInQlIN34WHsbvsH1aBaK297cM8cIEbiQqDt07cBpIAKeuFgRHipI/9h+Qv1heVktzNyicc1fDMCEc"
        
        if choice == "1":
            return default_id
        elif choice == "2":
            new_id = input("أدخل الـ Encrypted Product ID: ").strip()
            if new_id:
                return new_id
            else:
                print("❌ لم يتم إدخال ID، استخدام الافتراضي")
                return default_id
        else:
            print("❌ اختيار غير صحيح، استخدام الافتراضي")
            return default_id
    
    def run(self):
        """واجهة المستخدم الرئيسية"""
        print("=" * 60)
        print("🎯 Vodafone Egypt - استرداد الباقة")
        print("=" * 60)
        
        # إدخال البيانات
        phone_number = input("📱 أدخل رقم الهاتف (مثل 01005449464): ").strip()
        password = input("🔑 أدخل كلمة المرور: ").strip()
        
        # تسجيل الدخول
        print("\n" + "=" * 60)
        print("🔐 جاري تسجيل الدخول...")
        login_result = self.get_authorization(phone_number, password)
        
        if not login_result.get("success"):
            print(f"❌ فشل تسجيل الدخول: {login_result.get('message')}")
            return
        
        print("✅ تم تسجيل الدخول بنجاح!")
        
        # التحقق من أهلية الحساب
        self.check_account_eligibility(phone_number, login_result['access_token'])
        
        # الحصول على Encrypted ID
        encrypted_product_id = self.get_encrypted_id_from_user()
        
        # إرسال طلب استرداد الباقة
        print("\n" + "=" * 60)
        print("🚀 جاري معالجة الطلب...")
        result = self.request_money_back(phone_number, login_result['access_token'], encrypted_product_id)
        
        # عرض النتيجة
        self.display_result(result)
        
        # إذا كان الخطأ 500، جرب API بديل
        if result['status_code'] == 500:
            print("\n" + "=" * 60)
            print("⚠️  محاولة API بديل بسبب خطأ 500...")
            self.test_alternative_api(phone_number, login_result['access_token'], encrypted_product_id)

# تشغيل السكربت
if __name__ == "__main__":
    vf = VodafoneMoneyBack()
    
    try:
        vf.run()
        
        print("\n" + "=" * 60)
        print("👋 انتهت العملية")
        
    except KeyboardInterrupt:
        print("\n\n❌ تم إيقاف العملية")
    except Exception as e:
        print(f"\n\n💥 خطأ: {str(e)}")