import telebot
from telebot import types
import requests
import time
import json
from datetime import datetime, timedelta
from typing import Dict, Any
import re
import uuid
import os
import base64
import string
import random
from bs4 import BeautifulSoup

BOT_TOKEN = "8397332651:AAFcjIE0lN7EN2JymNqKtwRRRD9i1YW2WXM"
OWNER_IDS = [1280975567, 1730922310]
DEVELOPER_HANDLE = "@Abdu_Ewian"

bot = telebot.TeleBot(BOT_TOKEN)

DB_FILE = 'db.json'
PERSISTENT_OFFERS_FILE = 'persistent_offers.json'
DEFAULT_ACCESS_DAYS = 30

OFFER_CACHE = {}
CACHE_COUNTER = 0

# ====================================================================================
# 🔧 وظائف المساعدة
# ====================================================================================

def datetime_to_iso(dt_obj):
    """تحويل كائن datetime إلى نص ISO format أو None إذا كان None"""
    if dt_obj is None:
        return None
    
    # التحقق من نوع البيانات أولاً
    if isinstance(dt_obj, datetime):
        return dt_obj.isoformat()
    elif isinstance(dt_obj, str):
        # إذا كان نصاً بالفعل، أرجعه كما هو
        return dt_obj
    
    # إذا كان نوعاً آخر، حاول تحويله
    try:
        return str(dt_obj)
    except:
        return None

def iso_to_datetime(iso_str):
    """تحويل نص ISO format إلى كائن datetime"""
    if iso_str is None:
        return None
    try:
        # تحسين معالجة النصوص ذات تنسيق Z
        if isinstance(iso_str, str):
            if 'Z' in iso_str:
                iso_str = iso_str.replace('Z', '+00:00')
        return datetime.fromisoformat(iso_str)
    except Exception as e:
        # print(f"Debug: Failed to convert {iso_str} to datetime: {e}")
        return None

# ====================================================================================
# 📝 دالة تنظيف النص
# ====================================================================================

def clean_text_for_plain_send(text):
    """Removes Markdown V2 special characters"""
    if not text:
        return ""
    
    text_cleaned = str(text).replace('*', '').replace('_', '').replace('[', '').replace(']', '').replace('(', '').replace(')', '')
    return re.sub(r'\s+', ' ', text_cleaned).strip()

# ====================================================================================
# 📁 وظائف قاعدة البيانات
# ====================================================================================

def load_db() -> Dict[str, Any]:
    """Load bot data from JSON file"""
    data = {}
    try:
        with open(DB_FILE, 'r', encoding='utf-8') as f:
            data = json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        print("ملف قاعدة البيانات غير موجود أو تالف سيتم إنشاء ملف جديد")

    if 'users' not in data:
        data['users'] = {}
    
    data['admin_id'] = OWNER_IDS
    
    # إضافة قائمة الأدمن
    if 'admins' not in data:
        data['admins'] = []
    
    if 'access_days' not in data:
         data['access_days'] = DEFAULT_ACCESS_DAYS
         
    return data

def save_db(db_data: Dict[str, Any]):
    """Save bot data to JSON file"""
    try:
        with open(DB_FILE, 'w', encoding='utf-8') as f:
            json.dump(db_data, f, indent=4, ensure_ascii=False)
    except Exception as e:
        print(f"❌ خطأ في حفظ قاعدة البيانات: {e}")

DB = load_db()

# ====================================================================================
# 📁 تخزين الباقات المثبتة (24 ساعة)
# ====================================================================================

def load_persistent_offers():
    """تحميل الباقات المثبتة من الملف"""
    try:
        with open(PERSISTENT_OFFERS_FILE, 'r', encoding='utf-8') as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return {}

def save_persistent_offer(phone_number, offers):
    """حفظ الباقات المثبتة للرقم لمدة 24 ساعة"""
    all_offers = load_persistent_offers()
    
    # تحضير البيانات للتخزين - بدون dt_object
    offers_to_save = []
    for offer in offers:
        offer_copy = offer.copy()
        
        # إزالة dt_object لأنه غير ضروري ويسبب مشاكل في التسلسل
        if 'dt_object' in offer_copy:
            del offer_copy['dt_object']
        
        # التأكد من أن جميع القيم قابلة للتسلسل
        for key, value in offer_copy.items():
            if isinstance(value, datetime):
                offer_copy[key] = datetime_to_iso(value)
        
        offers_to_save.append(offer_copy)
    
    # حفظ مع وقت الإضافة
    all_offers[phone_number] = {
        'offers': offers_to_save,
        'created_at': datetime.now().isoformat(),
        'user_id': None  # سيتم تعبئته عند التثبيت
    }
    
    try:
        with open(PERSISTENT_OFFERS_FILE, 'w', encoding='utf-8') as f:
            json.dump(all_offers, f, indent=4, ensure_ascii=False, default=str)
    except Exception as e:
        print(f"❌ خطأ في حفظ الباقات المثبتة: {e}")
        return False
    
    print(f"✅ تم حفظ {len(offers)} باقة للرقم {phone_number}")
    return True

def get_persistent_offer(phone_number):
    """جلب الباقات المثبتة للرقم إذا لم تمر 24 ساعة"""
    all_offers = load_persistent_offers()
    
    if phone_number in all_offers:
        offer_data = all_offers[phone_number]
        created_at_str = offer_data['created_at']
        
        try:
            created_at = iso_to_datetime(created_at_str)
            # التحقق من أن الباقات لم تنتهي بعد 24 ساعة
            if created_at and (datetime.now() - created_at < timedelta(hours=24)):
                # إضافة short_id إذا لم يكن موجوداً (للتخزين القديم)
                offers = offer_data['offers']
                for i, offer in enumerate(offers):
                    if 'short_id' not in offer:
                        offer['short_id'] = str(i + 1)
                
                return offers
            else:
                # حذف الباقات المنتهية
                del all_offers[phone_number]
                with open(PERSISTENT_OFFERS_FILE, 'w', encoding='utf-8') as f:
                    json.dump(all_offers, f, indent=4, ensure_ascii=False, default=str)
        except Exception as e:
            print(f"❌ خطأ في معالجة الباقات المثبتة: {e}")
            # حذف البيانات التالفة
            del all_offers[phone_number]
            with open(PERSISTENT_OFFERS_FILE, 'w', encoding='utf-8') as f:
                json.dump(all_offers, f, indent=4, ensure_ascii=False, default=str)
    
    return None

def update_user_id_in_persistent(phone_number, user_id):
    """تحديث معرف المستخدم في الباقات المثبتة"""
    all_offers = load_persistent_offers()
    
    if phone_number in all_offers:
        all_offers[phone_number]['user_id'] = user_id
        try:
            with open(PERSISTENT_OFFERS_FILE, 'w', encoding='utf-8') as f:
                json.dump(all_offers, f, indent=4, ensure_ascii=False, default=str)
            return True
        except:
            return False
    return False

def cleanup_expired_persistent_offers():
    """تنظيف الباقات المنتهية"""
    all_offers = load_persistent_offers()
    expired_numbers = []
    
    for phone_number, data in all_offers.items():
        created_at_str = data['created_at']
        try:
            created_at = iso_to_datetime(created_at_str)
            if created_at and (datetime.now() - created_at >= timedelta(hours=24)):
                expired_numbers.append(phone_number)
        except:
            # إذا كان هناك خطأ في تحويل التاريخ، احذفه
            expired_numbers.append(phone_number)
    
    for number in expired_numbers:
        del all_offers[number]
    
    try:
        with open(PERSISTENT_OFFERS_FILE, 'w', encoding='utf-8') as f:
            json.dump(all_offers, f, indent=4, ensure_ascii=False, default=str)
    except:
        pass
    
    if expired_numbers:
        print(f"🧹 تم تنظيف {len(expired_numbers)} رقم منتهي")
        return len(expired_numbers)
    return 0

# ====================================================================================
# 🔧 وظائف التحقق
# ====================================================================================

def is_owner(user_id):
    """Check if the user is one of the defined owners"""
    return int(user_id) in OWNER_IDS

def is_admin(user_id):
    """Check if the user is admin"""
    local_db = load_db()
    return int(user_id) in local_db.get('admins', []) or is_owner(user_id)

def get_user_state(user_id):
    """Check user's login state (token and number)"""
    local_db = load_db()
    user_id_str = str(user_id)
    
    if user_id_str not in local_db['users']:
        return False
    
    user_data = local_db['users'][user_id_str]
    if user_data.get('token') and user_data.get('msisdn'):
        return True
    return False

def setup_user_data_if_needed(user_id, local_db):
    """Ensure user entry exists"""
    user_id_str = str(user_id)
    if user_id_str not in local_db['users']:
        local_db['users'][user_id_str] = {
            "msisdn": None,
            "token": None,
            "saved_id_back": None,
            "channel_name": "web",
            "last_login": None,
            "has_persistent": False,
            "persistent_number": None
        }
    return local_db

# ====================================================================================
# 🎯 الدوال الأساسية
# ====================================================================================

def show_main_menu(chat_id, user_id, message_id=None):
    """Displays the main menu with all buttons in keyboard"""
    local_db = load_db()
    user_id_str = str(user_id)
    
    # تنظيف الباقات المنتهية
    cleaned = cleanup_expired_persistent_offers()
    
    # التحقق من وجود باقات مثبتة للمستخدم
    has_persistent_offers = False
    persistent_number = None
    
    if user_id_str in local_db['users']:
        msisdn = local_db['users'][user_id_str].get('msisdn')
        if msisdn:
            # تحقق مباشرة من الملف
            offers = get_persistent_offer(msisdn)
            if offers:
                has_persistent_offers = True
                persistent_number = msisdn
    
    # إنشاء كيبورد
    markup = types.ReplyKeyboardMarkup(resize_keyboard=True, row_width=2)
    
    if is_admin(user_id):
        # قائمة الأدمن
        flex_renew_btn = types.KeyboardButton("🔄 تجديد باقات فلكس")
        moneyback_check_btn = types.KeyboardButton("💰 فحص ماني باك")
        
        # إضافة زر استرجاع الماني باك المثبت إذا كان هناك باقات
        if has_persistent_offers:
            persistent_moneyback_btn = types.KeyboardButton("💰 استرجاع ماني باك المثبت")
            markup.add(flex_renew_btn, moneyback_check_btn)
            markup.add(persistent_moneyback_btn)
        else:
            markup.add(flex_renew_btn, moneyback_check_btn)
        
        stats_btn = types.KeyboardButton("📊 الإحصائيات")
        admin_btn = types.KeyboardButton("👑 أوامر الأدمن")
        markup.add(stats_btn, admin_btn)
        
        welcome_text = "مرحباً بك في بوت استرجاع فودافون 🔥\n\nأنت أدمن - تم تفعيل الميزات المتقدمة ✅"
        if message_id:
            try:
                bot.edit_message_text(welcome_text, chat_id, message_id)
                bot.send_message(chat_id, "اختر من القائمة:", reply_markup=markup)
            except:
                bot.send_message(chat_id, welcome_text, reply_markup=markup)
        else:
            bot.send_message(chat_id, welcome_text, reply_markup=markup)
    
    else:
        # قائمة المستخدم العادي
        flex_renew_btn = types.KeyboardButton("🔄 تجديد باقات فلكس")
        moneyback_check_btn = types.KeyboardButton("💰 فحص ماني باك")
        
        # إضافة زر استرجاع الماني باك المثبت إذا كان هناك باقات
        if has_persistent_offers:
            persistent_moneyback_btn = types.KeyboardButton("💰 استرجاع ماني باك المثبت")
            markup.add(flex_renew_btn, moneyback_check_btn)
            markup.add(persistent_moneyback_btn)
        else:
            markup.add(flex_renew_btn, moneyback_check_btn)
        
        welcome_text = "مرحباً بك في بوت استرجاع فودافون 🔥"
        if message_id:
            try:
                bot.edit_message_text(welcome_text, chat_id, message_id)
                bot.send_message(chat_id, "اختر من القائمة:", reply_markup=markup)
            except:
                bot.send_message(chat_id, welcome_text, reply_markup=markup)
        else:
            bot.send_message(chat_id, welcome_text, reply_markup=markup)
    
    # حفظ حالة الباقات المثبتة
    if user_id_str in local_db['users']:
        local_db['users'][user_id_str]['has_persistent'] = has_persistent_offers
        local_db['users'][user_id_str]['persistent_number'] = persistent_number
        save_db(local_db)

def retry(func, chat_id, message_text, retries=3, delay=2):
    """Try executing the function for a specified number of times"""
    last_exception = None
    for i in range(retries):
        try:
            return func()
        except requests.exceptions.RequestException as e:
            last_exception = e
            time.sleep(delay)
        except Exception as e:
            last_exception = e
            time.sleep(delay)
    
    if last_exception:
        safe_error_text = clean_text_for_plain_send(f"فشلت جميع المحاولات بعد {retries} محاولات")
        raise Exception(safe_error_text)
    else:
        safe_error_text = clean_text_for_plain_send("فشلت جميع المحاولات لسبب غير معروف")
        raise Exception(safe_error_text)

def refund(id_back, t, n, channel_name, chat_id):
    """Execute the refund request"""
    NEW_UNSUBSCRIBED_MESSAGE = "فشل الاسترجاع لازم تستنا ساعه ➕ 5 دقايق من بدايه التجديد. بالخصم 🔥🚀"
    
    url_refund = "https://mobile.vodafone.com.eg/services/dxl/pom/productOrder"
    payload = {
        "channel": {"name": channel_name},
        "orderItem": [{
            "action": "add",
            "product": {
                "characteristic": [
                    {"name": "WorkflowName", "value": "SelfRefund"},
                    {"name": "EncProductID", "value": id_back},
                    {"name": "ActionID", "value": "10"}
                ],
                "relatedParty": [{"id": n, "name": "MSISDN", "role": "Subscriber"}]
            },
            "eCode": 0
        }],
        "@type": "MoneyBack"
    }
    
    headers_refund = {
        'User-Agent': "okhttp/4.11.0",
        'Connection': "Keep-Alive",
        'Accept': "application/json",
        'Accept-Encoding': "gzip",
        'Content-Type': "application/json",
        'api-host': "ProductOrderingManagement",
        'useCase': "MONEYBACK",
        'Authorization': f"Bearer {t}",
        'api-version': "v2",
        'clientId': "AnaVodafoneAndroid",
        'msisdn': n,
        'Accept-Language': "ar",
        'Content-Type': "application/json; charset=UTF-8"
    }
    
    ERROR_MESSAGES = {
        "2090": {
            "Money back capping 1 MI per quarter": "لقد استهلكت الحد الأقصى المسموح به لعمليات الاسترجاع مرة واحدة في الربع السنوي"
        },
        "1001": {
            "Usage exists": "لا يمكن استرجاع الباقة لأنك قمت باستهلاك جزء منها أو لم تستوف شروط الإلغاء"
        },
        "400": {
            "Invalid Parameter Value": "قيمة غير صحيحة في طلب الاسترجاع يرجى التأكد من اختيار الباقة الصحيحة",
            "Already Unsubscribed": NEW_UNSUBSCRIBED_MESSAGE
        }
    }
    
    try:
        res = retry(lambda: requests.post(url_refund, data=json.dumps(payload), headers=headers_refund), chat_id, "فشل الطلب")
    except Exception as e:
        bot.send_message(chat_id, f"❌ فشل الاتصال بخدمة الاسترجاع السبب {clean_text_for_plain_send(e)}")
        return False

    if res.status_code not in [200, 201]:
        error_data = {}
        error_code = str(res.status_code)
        error_reason = None
        
        try:
            error_data = res.json()
            error_code = error_data.get('code', str(res.status_code))
            error_reason = error_data.get('reason')
        except json.JSONDecodeError:
            pass
            
        custom_message = (
            ERROR_MESSAGES.get(error_code, {}).get(error_reason) or
            ERROR_MESSAGES.get(str(res.status_code), {}).get(error_reason)
        )

        try:
            if custom_message:
                if custom_message == NEW_UNSUBSCRIBED_MESSAGE:
                     bot.send_message(chat_id, custom_message)
                else:
                    bot.send_message(chat_id, f"🚨 سبب الفشل {custom_message}")
            elif error_reason:
                bot.send_message(chat_id, f"❌ فشل عملية الاسترجاع رمز حالة HTTP {res.status_code}")
                bot.send_message(chat_id, f"🚨 سبب الفشل من الخادم {clean_text_for_plain_send(error_reason)}")
            else:
                safe_raw_text = clean_text_for_plain_send(res.text)
                bot.send_message(chat_id, f"❌ فشل عملية الاسترجاع رمز حالة HTTP {res.status_code}")
                bot.send_message(chat_id, f"🚨 لم يتم العثور على سبب واضح في استجابة الخادم النص الخام {safe_raw_text}")

        except Exception as e:
            safe_raw_text = clean_text_for_plain_send(res.text)
            bot.send_message(chat_id, f"🚨 لم يتمكن من تحليل استجابة الخطأ كـ JSON النص الخام {safe_raw_text}")
            
        return False

    try:
        response_json = res.json()
        if response_json.get("state") == "Completed":
            bot.send_message(chat_id, f"✅ تم استرجاع الباقه بنجاح {channel_name}")
            return True
        else:
            error_message = response_json.get('message', 'حالة الطلب غير مكتملة أو فاشلة')
            safe_error_message = clean_text_for_plain_send(error_message)
            bot.send_message(chat_id, f"❌ فشل عملية الاسترجاع حالة الطلب غير مكتملة رسالة الخطأ {safe_error_message}")
            if response_json.get('state') == 'Failed':
                 bot.send_message(chat_id, "🚨 حالة الطلب كانت فاشلة Failed")
            return False

    except json.JSONDecodeError:
        if '{"state":"Completed"}' in res.text:
             bot.send_message(chat_id, f"✅ تم استرجاع الباقه بنجاح {channel_name}")
             return True
        
        safe_raw_text = clean_text_for_plain_send(res.text)
        bot.send_message(chat_id, f"❌ فشل عملية الاسترجاع لم يتمكن من تحليل الاستجابة النص الخام {safe_raw_text}")
        return False

def get_offers(t, n, chat_id, days_limit=20):
    """Get a list of refundable offers"""
    end_ts = int(datetime.now().timestamp() * 1000)
    start_ts = int((datetime.now() - timedelta(days=60)).timestamp() * 1000)
    url = f"https://web.vodafone.com.eg/services/dxl/usagemng/usage?relatedParty.id={n}&validFor.startDateTime={start_ts}&%40type=BalanceDetails&validFor.endDateTime={end_ts}"
    
    headers2 = {
        'User-Agent': "okhttp/4.11.0",
        'Connection': "Keep-Alive",
        'Accept': "application/json",
        'Accept-Encoding': "gzip",
        'api-host': "UsageManagementHost",
        'Authorization': f"Bearer {t}",
        'api-version': "v2",
        'clientId': "AnaVodafoneAndroid",
        'msisdn': n,
        'Content-Type': "application/json",
        'Accept-Language': "ar"
    }
    
    try:
        r = retry(lambda: requests.get(url, headers=headers2), chat_id, "فشل الطلب")
    except Exception as e:
        bot.send_message(chat_id, f"❌ فشل الحصول على قائمة الباقات السبب {clean_text_for_plain_send(e)}")
        return []

    if r.status_code != 200:
        bot.send_message(chat_id, f"❌ فشل الحصول على قائمة الباقات رمز حالة HTTP {r.status_code}")
        return []

    data = r.json()
    offers = []
    
    global OFFER_CACHE, CACHE_COUNTER
    OFFER_CACHE = {} 
    CACHE_COUNTER = 0

    limit_date = datetime.now() - timedelta(days=days_limit)
    
    for item in data:
        chars = item.get("usageCharacteristic", [])
        enc_product_id = None
        for ch in chars:
            if ch.get("name") == "EncProductID":
                enc_product_id = ch["value"]
                break
        
        if not enc_product_id:
             continue 

        desc = item.get("description", "وصف غير متوفر")
        date_str = item.get("date", "")
        
        dt = None
        date_formatted = "غير معروف"
        try:
            dt = datetime.fromisoformat(date_str.replace('Z', '+00:00')) if 'Z' in date_str else datetime.strptime(date_str, "%Y-%m-%dT%H:%M:%S")
            date_formatted = dt.strftime("%Y-%m-%d %I:%M %p")
        except Exception:
            pass
            
        if dt and dt < limit_date:
            continue

        CACHE_COUNTER += 1
        short_id = str(CACHE_COUNTER)
        
        offer_data = {
            'desc': desc, 
            'id_back': enc_product_id, 
            'date': date_formatted,
            'short_id': short_id,
            'dt_object': dt  # احفظ كائن datetime في الكاش فقط
        }
        
        OFFER_CACHE[short_id] = offer_data
        offers.append(offer_data)
        
    if not offers:
        bot.send_message(chat_id, f"❌ لم يتم العثور على أي باقات للاسترجاع خلال الـ {days_limit} يوماً الماضية")
        return []
    
    return offers

# ====================================================================================
# 🔍 دالة فحص رصيد ماني باك
# ====================================================================================

def check_moneyback_balance_full_report(token, phone_number, chat_id):
    """فحص رصيد ماني باك وتحليل النتائج مع جلب جميع المعلومات"""
    try:
        bot.send_message(chat_id, "🔍 جاري فحص جميع المعلومات...")
        
        # دالة جلب تقرير الاستهلاك
        def get_usage_data(token, phone_number):
            url = "https://web.vodafone.com.eg/services/dxl/usage/usageConsumptionReport"
            params = {
                "bucket.product.publicIdentifier": phone_number,
                "@type": "aggregated"
            }
            headers = {
                "Authorization": f"Bearer {token}",
                "msisdn": phone_number,
                "Accept-Language": "ar",
                "User-Agent": "Mozilla/5.0",
                "Accept": "application/json",
                "Content-Type": "application/json"
            }

            try:
                r = requests.get(url, params=params, headers=headers, timeout=30)
                if r.status_code == 200:
                    return r.json()
                else:
                    return None
            except:
                return None

        # جلب البيانات
        data = get_usage_data(token, phone_number)
        if not data:
            bot.send_message(chat_id, "❌ فشل في جلب بيانات الاستهلاك")
            return

        # تحليل البيانات لجميع المعلومات
        result = {
            "balance": None,
            "flex_current": None,
            "flex_next_cycle": None,
            "family_minutes": None,
            "money_back": None,
        }
        
        for block in data:
            # الرصيد
            if block.get("@type") == "Tariff":
                try:
                    bal = block["bucket"][0]["bucketBalance"][0]["remainingValue"]["amount"]
                    result["balance"] = bal
                except:
                    pass

            # فليكسات الباقة الحالية
            elif block.get("@type") == "FLEX":
                try:
                    b = block["bucket"][0]
                    remaining = b["bucketBalance"][0]["remainingValue"]["amount"]
                    used = b["bucketCounter"][0]["value"]["amount"]
                    end_date = b["bucketBalance"][0]["validFor"]["endDateTime"]
                    result["flex_current"] = {
                        "remaining": remaining,
                        "used": used,
                        "end_date": end_date
                    }
                except:
                    pass

            # باقي الأنواع
            elif block.get("@type") == "OTHERS":
                for item in block.get("bucket", []):
                    usage = item.get("usageType")
                    product_names = [p.get("name", "").lower() for p in item.get("product", [])]

                    # تجاهل فليكساوية ونقاط وضرائب
                    if "flexawaya" in product_names or "tax" in product_names or "esp eligibility" in product_names:
                        continue

                    # فليكسات الباقة الجاية
                    if usage == "limit":
                        try:
                            result["flex_next_cycle"] = item["bucketBalance"][0]["remainingValue"]["amount"]
                        except:
                            pass

                    # دقائق العيلة
                    elif usage == "mins":
                        try:
                            mins = item["bucketBalance"][0]["remainingValue"]["amount"]
                            used = item["bucketCounter"][0]["value"]["amount"]
                            result["family_minutes"] = {"remaining": mins, "used": used}
                        except:
                            pass

                    # الموني باك
                    elif usage == "money":
                        try:
                            result["money_back"] = item["bucketBalance"][0]["remainingValue"]["amount"]
                        except:
                            pass

        # عرض جميع النتائج
        message_parts = ["📊 تقرير كامل عن الخط:\n"]
        
        # الرصيد
        message_parts.append("💳 الرصيد:")
        if result["balance"] is not None:
            message_parts.append(f"• المتبقي: {result['balance']} جنيه")
        else:
            message_parts.append("• لا توجد بيانات")

        # فليكسات الباقة الحالية
        message_parts.append("\n⚡ فليكسات الباقة الحالية:")
        if result["flex_current"]:
            fc = result["flex_current"]
            message_parts.append(f"• الفليكسات المتبقية: {fc['remaining']} فليكس")
            message_parts.append(f"• الفليكسات المستخدمة: {fc['used']} فليكس")
            message_parts.append(f"• تاريخ انتهاء الفليكسات: {fc['end_date'][:10]}")
        else:
            message_parts.append("• لا توجد بيانات")

        # فليكسات الباقة الجاية
        message_parts.append("\n📅 فليكسات الباقة الجاية:")
        if result["flex_next_cycle"] is not None:
            message_parts.append(f"• فليكسات الباقة القادمة: {result['flex_next_cycle']} فليكس")
        else:
            message_parts.append("• لا توجد بيانات")

        # دقائق العيلة
        message_parts.append("\n🔊 دقائق العيلة (Family Mins):")
        if result["family_minutes"]:
            fm = result["family_minutes"]
            message_parts.append(f"• المتبقي: {fm['remaining']} دقيقة")
            message_parts.append(f"• المستخدم: {fm['used']} دقيقة")
        else:
            message_parts.append("• لا توجد بيانات")

        # الموني باك مع التحليل
        message_parts.append("\n💰 رصيد Money Back:")
        if result["money_back"] is not None:
            money_back_amount = float(result["money_back"])
            message_parts.append(f"• المتبقي: {money_back_amount} جنيه")
            
            # تحليل الماني باك
            if money_back_amount >= 600:
                message_parts.append(f"📊 النتيجة: ماني باك مرتين هذا الشهر")
            else:
                message_parts.append(f"📊 النتيجة: مره ماني باك فقط هذا الشهر")
            
            message_parts.append(f"ℹ️ ملاحظة: ماني باك بيتحدث كل 32 يوم")
        else:
            message_parts.append("• لا توجد بيانات")

        # إرسال الرسالة الكاملة
        full_message = "\n".join(message_parts)
        bot.send_message(chat_id, full_message)
        
    except Exception as e:
        bot.send_message(chat_id, f"❌ خطأ في فحص المعلومات: {clean_text_for_plain_send(str(e))}")

# ====================================================================================
# 🔄 دالة تجديد باقات فلكس
# ====================================================================================

def renew_flex_packages(token, phone_number, chat_id):
    """تجديد باقات الفلكس"""
    try:
        bot.send_message(chat_id, "🔄 جاري تجديد باقات الفلكس...")
        
        # ريكوست تجديد الفلكس
        url = "https://mobile.vodafone.com.eg/services/dxl/pom/productOrder"
        payload = {
            "channel": {"name": "web"},
            "orderItem": [{
                "action": "add",
                "product": {
                    "characteristic": [
                        {"name": "WorkflowName", "value": "FlexRenewal"},
                        {"name": "ActionID", "value": "15"}
                    ],
                    "relatedParty": [{"id": phone_number, "name": "MSISDN", "role": "Subscriber"}]
                },
                "eCode": 0
            }],
            "@type": "FlexRenewal"
        }
        
        headers = {
            'User-Agent': "okhttp/4.11.0",
            'Connection': "Keep-Alive",
            'Accept': "application/json",
            'Accept-Encoding': "gzip",
            'Content-Type': "application/json",
            'api-host': "ProductOrderingManagement",
            'useCase': "FLEX_RENEWAL",
            'Authorization': f"Bearer {token}",
            'api-version': "v2",
            'clientId': "AnaVodafoneAndroid",
            'msisdn': phone_number,
            'Accept-Language': "ar",
            'Content-Type': "application/json; charset=UTF-8"
        }
        
        response = requests.post(url, data=json.dumps(payload), headers=headers, timeout=30)
        
        if response.status_code == 200 or response.status_code == 201:
            bot.send_message(chat_id, "✅ تم تجديد باقات الفلكس بنجاح")
            return True
        else:
            bot.send_message(chat_id, f"❌ فشل تجديد باقات الفلكس: {response.status_code}")
            return False
            
    except Exception as e:
        bot.send_message(chat_id, f"❌ خطأ في تجديد الفلكس: {clean_text_for_plain_send(str(e))}")
        return False

# ====================================================================================
# 👑 لوحة تحكم المالك والأدمن
# ====================================================================================

def show_admin_panel(chat_id):
    """Display the admin control panel"""
    markup = types.InlineKeyboardMarkup(row_width=1)
    
    # زر الإحصائيات
    stats_btn = types.InlineKeyboardButton("📊 الإحصائيات", callback_data='admin_stats')
    
    # زر الإرسال للجميع
    broadcast_btn = types.InlineKeyboardButton("📢 إرسال إشعار للجميع", callback_data='admin_broadcast')
    
    # زر حظر مستخدم
    ban_btn = types.InlineKeyboardButton("🚫 حظر مستخدم", callback_data='admin_ban_user')
    
    # زر فك حظر مستخدم
    unban_btn = types.InlineKeyboardButton("✅ فك حظر مستخدم", callback_data='admin_unban_user')
    
    # زر إضافة أدمن
    add_admin_btn = types.InlineKeyboardButton("👨‍💼 إضافة أدمن", callback_data='admin_add_admin')
    
    # زر إزالة أدمن
    remove_admin_btn = types.InlineKeyboardButton("🗑️ إزالة أدمن", callback_data='admin_remove_admin')
    
    # زر عرض المستخدمين
    list_users_btn = types.InlineKeyboardButton("👥 عرض المستخدمين", callback_data='admin_list_users')
    
    # زر الرجوع للقائمة الرئيسية
    back_btn = types.InlineKeyboardButton("🔙 رجوع", callback_data='admin_back_to_main')
    
    markup.add(stats_btn, broadcast_btn, ban_btn, unban_btn, add_admin_btn, remove_admin_btn, list_users_btn, back_btn)
    
    bot.send_message(chat_id, "👑 لوحة تحكم الإدارة", reply_markup=markup)

# ====================================================================================
# 📊 وظائف الإحصائيات والإدارة
# ====================================================================================

def show_stats_command(chat_id):
    """عرض إحصائيات البوت"""
    local_db = load_db()
    persistent_offers = load_persistent_offers()
    
    total_users = len(local_db.get('users', {}))
    active_users = sum(1 for user in local_db.get('users', {}).values() if user.get('token'))
    banned_users = sum(1 for user in local_db.get('users', {}).values() if user.get('banned'))
    admins_count = len(local_db.get('admins', []))
    owners_count = len(OWNER_IDS)
    
    # عدد الباقات المثبتة
    active_persistent = 0
    for phone, data in persistent_offers.items():
        created_at_str = data['created_at']
        try:
            created_at = iso_to_datetime(created_at_str)
            if created_at and (datetime.now() - created_at < timedelta(hours=24)):
                active_persistent += 1
        except:
            pass
    
    stats_message = (
        f"📊 إحصائيات البوت:\n\n"
        f"👥 إجمالي المستخدمين: {total_users}\n"
        f"✅ المستخدمين النشطين: {active_users}\n"
        f"🚫 المستخدمين المحظورين: {banned_users}\n"
        f"📌 الباقات المثبتة النشطة: {active_persistent}\n"
        f"👨‍💼 عدد الأدمن: {admins_count}\n"
        f"👑 عدد المالكين: {owners_count}\n"
        f"📅 آخر تحديث: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"
    )
    
    bot.send_message(chat_id, stats_message)

def handle_broadcast(message):
    """معالجة الإرسال للجميع"""
    if not is_admin(message.from_user.id):
        return
    
    chat_id = message.chat.id
    broadcast_text = message.text
    
    local_db = load_db()
    users = local_db.get('users', {})
    
    success_count = 0
    fail_count = 0
    
    bot.send_message(chat_id, f"🔄 جاري الإرسال لـ {len(users)} مستخدم...")
    
    for user_id_str in users.keys():
        try:
            bot.send_message(int(user_id_str), broadcast_text)
            success_count += 1
        except:
            fail_count += 1
        time.sleep(0.1)
    
    result_message = (
        f"✅ تم الانتهاء من الإرسال:\n"
        f"✔️ تم الإرسال بنجاح: {success_count}\n"
        f"❌ فشل الإرسال: {fail_count}"
    )
    
    bot.send_message(chat_id, result_message)

def handle_ban_user(message):
    """معالجة حظر مستخدم"""
    if not is_admin(message.from_user.id):
        return
    
    chat_id = message.chat.id
    
    try:
        user_id_to_ban = int(message.text.strip())
        user_id_str = str(user_id_to_ban)
        
        if is_owner(user_id_to_ban):
            bot.send_message(chat_id, "❌ لا يمكن حظر المالك")
            return
        
        if is_admin(user_id_to_ban):
            bot.send_message(chat_id, "⚠️ هذا المستخدم أدمن، يجب إزالته من الأدمن أولاً")
            return
        
        local_db = load_db()
        
        if user_id_str not in local_db.get('users', {}):
            bot.send_message(chat_id, "❌ المستخدم غير موجود")
            return
        
        # إضافة حقل الحظر
        local_db['users'][user_id_str]['banned'] = True
        save_db(local_db)
        
        bot.send_message(chat_id, f"✅ تم حظر المستخدم ID: {user_id_to_ban}")
        
    except ValueError:
        bot.send_message(chat_id, "❌ يرجى إدخال ID صحيح")
    except Exception as e:
        bot.send_message(chat_id, f"❌ خطأ: {clean_text_for_plain_send(str(e))}")

def handle_unban_user(message):
    """معالجة فك حظر مستخدم"""
    if not is_admin(message.from_user.id):
        return
    
    chat_id = message.chat.id
    
    try:
        user_id_to_unban = int(message.text.strip())
        user_id_str = str(user_id_to_unban)
        
        local_db = load_db()
        
        if user_id_str not in local_db.get('users', {}):
            bot.send_message(chat_id, "❌ المستخدم غير موجود")
            return
        
        # إزالة حقل الحظر
        local_db['users'][user_id_str]['banned'] = False
        save_db(local_db)
        
        bot.send_message(chat_id, f"✅ تم فك حظر المستخدم ID: {user_id_to_unban}")
        
    except ValueError:
        bot.send_message(chat_id, "❌ يرجى إدخال ID صحيح")
    except Exception as e:
        bot.send_message(chat_id, f"❌ خطأ: {clean_text_for_plain_send(str(e))}")

def handle_add_admin(message):
    """إضافة أدمن جديد"""
    if not is_owner(message.from_user.id):
        return
    
    chat_id = message.chat.id
    
    try:
        admin_id = int(message.text.strip())
        
        if admin_id in OWNER_IDS:
            bot.send_message(chat_id, "⚠️ هذا المستخدم مالك بالفعل")
            return
        
        local_db = load_db()
        
        if admin_id in local_db.get('admins', []):
            bot.send_message(chat_id, "⚠️ هذا المستخدم أدمن بالفعل")
            return
        
        local_db['admins'].append(admin_id)
        save_db(local_db)
        
        bot.send_message(chat_id, f"✅ تم إضافة الأدمن ID: {admin_id}")
        
    except ValueError:
        bot.send_message(chat_id, "❌ يرجى إدخال ID صحيح")
    except Exception as e:
        bot.send_message(chat_id, f"❌ خطأ: {clean_text_for_plain_send(str(e))}")

def handle_remove_admin(message):
    """إزالة أدمن"""
    if not is_owner(message.from_user.id):
        return
    
    chat_id = message.chat.id
    
    try:
        admin_id = int(message.text.strip())
        
        if admin_id in OWNER_IDS:
            bot.send_message(chat_id, "❌ لا يمكن إزالة المالك")
            return
        
        local_db = load_db()
        
        if admin_id not in local_db.get('admins', []):
            bot.send_message(chat_id, "❌ هذا المستخدم ليس أدمن")
            return
        
        local_db['admins'].remove(admin_id)
        save_db(local_db)
        
        bot.send_message(chat_id, f"✅ تم إزالة الأدمن ID: {admin_id}")
        
    except ValueError:
        bot.send_message(chat_id, "❌ يرجى إدخال ID صحيح")
    except Exception as e:
        bot.send_message(chat_id, f"❌ خطأ: {clean_text_for_plain_send(str(e))}")

# ====================================================================================
# 🎯 النظام الجديد: تسجيل الدخول
# ====================================================================================

# ====================================================================================
# 🎯 النظام الجديد: تسجيل الدخول (محاكاة المتصفح)
# ====================================================================================

def generation_link(length):
    letters = string.ascii_lowercase
    return ''.join(random.choice(letters) for _ in range(length))

def login_vodafone(number, password, chat_id):
    """تسجيل الدخول إلى فودافون وإرجاع التوكن باستخدام محاكاة المتصفح"""
    bot.send_message(chat_id, "🔄 جاري تسجيل الدخول (محاكاة المتصفح)...")
    
    session = requests.Session()
    # إضافة headers للمتصفح لتجنب الحظر
    session.headers.update({
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
        'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,image/apng,*/*;q=0.8',
        'Accept-Language': 'en-GB,en;q=0.9,ar;q=0.8',
    })
    
    try:
        # 1. الحصول على الرابط الأولي والـ Execution Action

        url_action = f'https://web.vodafone.com.eg/auth/realms/vf-realm/protocol/openid-connect/auth?client_id' \
                     f'=website&redirect_uri=https%3A%2F%2Fweb.vodafone.com.eg%2Far%2FKClogin&state=286d1217-db14' \
                     f'-4846-86c1-9539beea01ed&response_mode=query&response_type=code&scope=openid&nonce=' \
                     f'{generation_link(10)}&kc_locale=en'
        
        response_url_action = session.get(url_action, timeout=30)
        soup = BeautifulSoup(response_url_action.content, 'html.parser')
        form = soup.find('form')
        
        if not form:
            page_title = soup.title.string if soup.title else "No Title"
            bot.send_message(chat_id, f"❌ لم يتم العثور على نموذج الدخول\n📄 عنوان الصفحة: {page_title}\n🌐 رابط: {response_url_action.url}")
            # للتصحيح: حفظ محتوى الصفحة في ملف
            try:
                with open("login_error.html", "w", encoding="utf-8") as f:
                    f.write(str(soup))
            except:
                pass
            return None
        
        get_url_action = form.get('action')
        if not get_url_action:
            bot.send_message(chat_id, "❌ لم يتم العثور على رابط الدخول")
            return None
        
        # 2. إرسال بيانات الدخول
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
        
        response_login = session.post(get_url_action, headers=header_request, data=data, timeout=30, allow_redirects=True)
        check_login = str(response_login.url)
        
        # 3. التحقق من الدخول واستخراج الكود
        if 'KClogin' in check_login and 'code=' in check_login:
            _code = check_login.split('code=')[1]
            if '&' in _code:
                _code = _code.split('&')[0]
            
            # 4. استبدال الكود بالتوكن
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
            
            token_response = session.post(
                'https://web.vodafone.com.eg/auth/realms/vf-realm/protocol/openid-connect/token',
                headers=header_access_token, data=data_access_token, timeout=30
            )
            
            if token_response.status_code == 200:
                jwt_data = token_response.json()
                access_token = jwt_data.get('access_token')
                if access_token:
                    # فحص التوكن للتأكد
                    try:
                        parts = access_token.split('.')
                        if len(parts) >= 2:
                            payload = parts[1]
                            padding = 4 - len(payload) % 4
                            if padding != 4:
                                payload += "=" * padding
                            decoded_payload = base64.b64decode(payload).decode('utf-8')
                            payload_data = json.loads(decoded_payload)
                            token_msisdn = payload_data.get('preferred_username', '')
                            # bot.send_message(chat_id, f"✅ رقم الهاتف في التوكن: {token_msisdn}")
                    except:
                        pass
                    
                    return access_token
            
            bot.send_message(chat_id, f"❌ فشل الحصول على التوكن: {token_response.status_code}")
            return None
        else:
            bot.send_message(chat_id, "❌ الرقم أو كلمة المرور غير صحيحة")
            return None
            
    except Exception as e:
        bot.send_message(chat_id, f"❌ خطأ في التسجيل: {clean_text_for_plain_send(str(e))}")
        return None

# ====================================================================================
# 🎯 عرض قائمة تثبيت ماني باك
# ====================================================================================

def show_fixed_moneyback_menu(chat_id, token, number):
    """عرض قائمة الباقات المثبتة بعد تسجيل الدخول"""
    # عرض زر تثبيت ماني باك
    markup = types.InlineKeyboardMarkup(row_width=1)
    
    fix_btn = types.InlineKeyboardButton(
        "📌 تثبيت ماني باك", 
        callback_data=f"fix_moneyback_{number}"
    )
    
    markup.add(fix_btn)
    bot.send_message(chat_id, "✅ تم تسجيل الدخول بنجاح!\n\nاختر 'تثبيت ماني باك' لرؤية الباقات المتاحة للرقم وتثبيتها لمدة 24 ساعة.", reply_markup=markup)
    
    # حفظ بيانات المستخدم
    local_db = load_db()
    user_id = chat_id
    user_id_str = str(user_id)
    
    if user_id_str not in local_db['users']:
        local_db = setup_user_data_if_needed(user_id, local_db)
    
    local_db['users'][user_id_str]['token'] = token
    local_db['users'][user_id_str]['msisdn'] = number
    local_db['users'][user_id_str]['last_login'] = datetime.now().isoformat()
    
    save_db(local_db)

def show_offers_to_fix(chat_id, offers, number, user_id):
    """عرض الباقات للتثبيت"""
    if not offers:
        bot.send_message(chat_id, "❌ لم يتم العثور على باقات للاسترجاع")
        return
    
    markup = types.InlineKeyboardMarkup(row_width=1)
    
    for i, offer in enumerate(offers[:10], 1):  # عرض أول 10 باقات
        short_id = offer['short_id']
        desc = offer['desc'][:30] + "..." if len(offer['desc']) > 30 else offer['desc']
        safe_desc = clean_text_for_plain_send(desc)
        
        button = types.InlineKeyboardButton(
            f"📌 {i}. {safe_desc}",
            callback_data=f"select_fix_{number}_{short_id}"
        )
        markup.add(button)
    
    # زر تثبيت كل الباقات
    fix_all_btn = types.InlineKeyboardButton(
        "📌 تثبيت كل الباقات", 
        callback_data=f"fix_all_{number}"
    )
    markup.add(fix_all_btn)
    
    back_btn = types.InlineKeyboardButton("🔙 رجوع", callback_data='back_to_main')
    markup.add(back_btn)
    
    # تحديث معرف المستخدم في الباقات المثبتة
    update_user_id_in_persistent(number, user_id)
    
    bot.send_message(
        chat_id, 
        f"🔍 اختر الباقة التي تريد تثبيتها للرقم {number}:\n(سيتم حفظ الباقات المثبتة لمدة 24 ساعة)",
        reply_markup=markup
    )

def show_fixed_offers_list(chat_id, offers, number):
    """عرض الباقات المثبتة للاسترجاع"""
    if not offers:
        bot.send_message(chat_id, "❌ لا توجد باقات مثبتة لهذا الرقم")
        return
    
    markup = types.InlineKeyboardMarkup(row_width=1)
    
    for i, offer in enumerate(offers[:10], 1):
        short_id = offer['short_id']
        desc = offer['desc'][:30] + "..." if len(offer['desc']) > 30 else offer['desc']
        safe_desc = clean_text_for_plain_send(desc)
        
        button = types.InlineKeyboardButton(
            f"💰 {i}. استرجاع: {safe_desc}",
            callback_data=f"refund_fixed_{number}_{short_id}"
        )
        markup.add(button)
    
    # زر تحديث الباقات
    refresh_btn = types.InlineKeyboardButton(
        "🔄 تحديث الباقات", 
        callback_data=f"refresh_fixed_{number}"
    )
    markup.add(refresh_btn)
    
    back_btn = types.InlineKeyboardButton("🔙 رجوع", callback_data='back_to_main')
    markup.add(back_btn)
    
    bot.send_message(
        chat_id, 
        f"📋 الباقات المثبتة للرقم {number}:\n(اختر الباقة للاسترجاع)",
        reply_markup=markup
    )

# ====================================================================================
# 🚀 الأمر start
# ====================================================================================

@bot.message_handler(commands=['start'])
def send_welcome(message):
    """Welcome message"""
    user_id = message.from_user.id
    chat_id = message.chat.id
    user_id_str = str(user_id)
    
    # جمع معلومات المستخدم
    first_name = message.from_user.first_name or ""
    last_name = message.from_user.last_name or ""
    username = message.from_user.username
    
    name_display = f"{clean_text_for_plain_send(first_name)} {clean_text_for_plain_send(last_name)}".strip() if first_name or last_name else "غير متوفر"
    handle_display = f"@{username}" if username else "غير متوفر"
    
    user_info_display = (
        f"👤 اسم المستخدم: {name_display}\n"
        f"🆔 الـ ID: {user_id}\n"
        f"🔗 المعرف: {handle_display}\n"
        "---"
    )
    
    # التحقق من الحظر
    local_db = load_db()
    if user_id_str in local_db.get('users', {}) and local_db['users'][user_id_str].get('banned'):
        bot.send_message(chat_id, "❌ تم حظرك من استخدام البوت")
        return
    
    # تنظيف الباقات المنتهية
    cleanup_expired_persistent_offers()
    
    # عرض رسالة الترحيب
    welcome_message = f"{user_info_display}\nمرحباً بك في بوت استرجاع فودافون 🔥"
    bot.send_message(chat_id, welcome_message)
    
    # عرض القائمة الرئيسية
    show_main_menu(chat_id, user_id)

# ====================================================================================
# 🎯 معالج الكيبورد
# ====================================================================================

@bot.message_handler(func=lambda message: True)
def handle_keyboard_buttons(message):
    """معالجة أزرار الكيبورد"""
    user_id = message.from_user.id
    chat_id = message.chat.id
    user_id_str = str(user_id)
    
    # التحقق من الحظر
    local_db = load_db()
    if user_id_str in local_db.get('users', {}) and local_db['users'][user_id_str].get('banned'):
        bot.send_message(chat_id, "❌ تم حظرك من استخدام البوت")
        return
    
    text = message.text.strip()
    
    # زر تجديد باقات فلكس (النظام الجديد)
    if text == "🔄 تجديد باقات فلكس":
        msg = bot.send_message(chat_id, "📱 أرسل رقم الهاتف (يبدأ بـ 01 ويتكون من 11 رقم):")
        bot.register_next_step_handler(msg, process_new_flex_number)
    
    # زر فحص ماني باك
    elif text == "💰 فحص ماني باك":
        msg = bot.send_message(chat_id, "📱 أرسل رقم الهاتف (يبدأ بـ 01 ويتكون من 11 رقم):")
        bot.register_next_step_handler(msg, process_check_number)
    
    # زر استرجاع ماني باك المثبت
    elif text == "💰 استرجاع ماني باك المثبت":
        handle_persistent_moneyback(chat_id, user_id)
    
    # زر الإحصائيات (للأدمن فقط)
    elif text == "📊 الإحصائيات":
        if not is_admin(user_id):
            bot.send_message(chat_id, "❌ غير مسموح لك باستخدام هذه الخاصية")
            show_main_menu(chat_id, user_id)
            return
        show_stats_command(chat_id)
    
    # زر أوامر الأدمن (للأدمن فقط)
    elif text == "👑 أوامر الأدمن":
        if not is_admin(user_id):
            bot.send_message(chat_id, "❌ غير مسموح لك باستخدام هذه الخاصية")
            show_main_menu(chat_id, user_id)
            return
        show_admin_panel(chat_id)
    
    # أي رسالة أخرى
    else:
        bot.send_message(chat_id, "🚫 أمر غير معروف، استخدم الأزرار في الكيبورد")
        show_main_menu(chat_id, user_id)

def process_new_flex_number(message):
    """معالجة رقم تجديد الفلكس (النظام الجديد)"""
    chat_id = message.chat.id
    user_id = message.from_user.id
    
    number = message.text.strip()
    
    if not number.startswith('01') or not number.isnumeric() or len(number) != 11:
        msg = bot.send_message(chat_id, "❌ يرجى إدخال رقم هاتف صحيح يبدأ بـ 01 ويتكون من 11 رقمًا")
        bot.register_next_step_handler(msg, process_new_flex_number)
        return
    
    # حفظ الرقم مؤقتاً
    local_db = load_db()
    user_id_str = str(user_id)
    
    if user_id_str not in local_db['users']:
        local_db = setup_user_data_if_needed(user_id, local_db)
    
    local_db['users'][user_id_str]['temp_number'] = number
    save_db(local_db)
    
    # طلب الباسورد
    msg = bot.send_message(chat_id, "🔑 أرسل كلمة المرور (باسورد أنا فودافون):")
    bot.register_next_step_handler(msg, process_new_flex_password)

def process_new_flex_password(message):
    """معالجة باسورد تجديد الفلكس (النظام الجديد)"""
    chat_id = message.chat.id
    user_id = message.from_user.id
    user_id_str = str(user_id)
    
    local_db = load_db()
    
    if user_id_str not in local_db['users'] or 'temp_number' not in local_db['users'][user_id_str]:
        bot.send_message(chat_id, "❌ حدث خطأ يرجى البدء من جديد")
        show_main_menu(chat_id, user_id)
        return
    
    number = local_db['users'][user_id_str]['temp_number']
    password = message.text.strip()
    
    # مسح البيانات المؤقتة
    del local_db['users'][user_id_str]['temp_number']
    save_db(local_db)
    
    # تسجيل الدخول
    token = login_vodafone(number, password, chat_id)
    
    if token:
        # عرض قائمة تثبيت ماني باك
        show_fixed_moneyback_menu(chat_id, token, number)
    else:
        show_main_menu(chat_id, user_id)

def process_check_number(message):
    """معالجة رقم فحص الماني باك"""
    chat_id = message.chat.id
    user_id = message.from_user.id
    
    number = message.text.strip()
    
    if not number.startswith('01') or not number.isnumeric() or len(number) != 11:
        msg = bot.send_message(chat_id, "❌ يرجى إدخال رقم هاتف صحيح يبدأ بـ 01 ويتكون من 11 رقمًا")
        bot.register_next_step_handler(msg, process_check_number)
        return
    
    # حفظ الرقم مؤقتاً
    local_db = load_db()
    user_id_str = str(user_id)
    
    if user_id_str not in local_db['users']:
        local_db = setup_user_data_if_needed(user_id, local_db)
    
    local_db['users'][user_id_str]['temp_number_check'] = number
    save_db(local_db)
    
    # طلب الباسورد
    msg = bot.send_message(chat_id, "🔑 أرسل كلمة المرور (باسورد أنا فودافون):")
    bot.register_next_step_handler(msg, process_check_password)

def process_check_password(message):
    """معالجة باسورد فحص الماني باك"""
    chat_id = message.chat.id
    user_id = message.from_user.id
    user_id_str = str(user_id)
    
    local_db = load_db()
    
    if user_id_str not in local_db['users'] or 'temp_number_check' not in local_db['users'][user_id_str]:
        bot.send_message(chat_id, "❌ حدث خطأ يرجى البدء من جديد")
        show_main_menu(chat_id, user_id)
        return
    
    number = local_db['users'][user_id_str]['temp_number_check']
    password = message.text.strip()
    
    # مسح البيانات المؤقتة
    del local_db['users'][user_id_str]['temp_number_check']
    save_db(local_db)
    
    bot.send_message(chat_id, "🔄 جاري تسجيل الدخول...")
    
    # تسجيل الدخول
    token = login_vodafone(number, password, chat_id)
    
    if token:
        # فحص الماني باك
        check_moneyback_balance_full_report(token, number, chat_id)
        
        # عرض زر الرجوع
        markup = types.InlineKeyboardMarkup()
        back_btn = types.InlineKeyboardButton("🔙 رجوع", callback_data='back_to_main')
        markup.add(back_btn)
        bot.send_message(chat_id, "انتهى الفحص، يمكنك الرجوع للقائمة:", reply_markup=markup)
        
    else:
        show_main_menu(chat_id, user_id)

def handle_persistent_moneyback(chat_id, user_id):
    """معالجة طلب استرجاع ماني باك المثبت"""
    user_id_str = str(user_id)
    local_db = load_db()
    
    # التحقق من وجود رقم مسجل للمستخدم
    if user_id_str not in local_db['users'] or not local_db['users'][user_id_str].get('msisdn'):
        bot.send_message(chat_id, "❌ يجب تسجيل الدخول أولاً باستخدام زر 'تجديد باقات فلكس'")
        show_main_menu(chat_id, user_id)
        return
    
    number = local_db['users'][user_id_str]['msisdn']
    
    # جلب الباقات المثبتة
    offers = get_persistent_offer(number)
    
    if offers:
        show_fixed_offers_list(chat_id, offers, number)
    else:
        # محاولة جلب الباقات إذا كان هناك توكن
        token = local_db['users'][user_id_str].get('token')
        if token:
            bot.send_message(chat_id, "🔄 جاري تحديث الباقات المثبتة...")
            offers = get_offers(token, number, chat_id, days_limit=20)
            if offers:
                save_persistent_offer(number, offers)
                update_user_id_in_persistent(number, user_id)
                show_fixed_offers_list(chat_id, offers, number)
            else:
                bot.send_message(chat_id, "❌ لا توجد باقات متاحة للاسترجاع")
                show_main_menu(chat_id, user_id)
        else:
            bot.send_message(chat_id, "❌ يجب تسجيل الدخول أولاً")
            show_main_menu(chat_id, user_id)

# ====================================================================================
# 🎯 معالج الأزرار (Callback Handler)
# ====================================================================================

@bot.callback_query_handler(func=lambda call: True)
def callback_handler(call):
    """معالجة جميع الأزرار"""
    user_id = call.from_user.id
    chat_id = call.message.chat.id
    message_id = call.message.message_id
    
    # معالجة زر الرجوع
    if call.data == 'back_to_main':
        try:
            bot.delete_message(chat_id, message_id)
        except:
            pass
        show_main_menu(chat_id, user_id)
        return
    
    # معالجة زر الرجوع في لوحة الأدمن
    if call.data == 'admin_back_to_main':
        try:
            bot.delete_message(chat_id, message_id)
        except:
            pass
        show_main_menu(chat_id, user_id)
        return
    
    # تثبيت ماني باك
    if call.data.startswith('fix_moneyback_'):
        number = call.data.replace('fix_moneyback_', '')
        
        # جلب التوكن من قاعدة البيانات
        local_db = load_db()
        user_id_str = str(user_id)
        token = None
        
        if user_id_str in local_db['users']:
            if local_db['users'][user_id_str].get('msisdn') == number:
                token = local_db['users'][user_id_str].get('token')
        
        if token:
            offers = get_offers(token, number, chat_id, days_limit=20)
            if offers:
                show_offers_to_fix(chat_id, offers, number, user_id)
            else:
                bot.answer_callback_query(call.id, "❌ لم يتم العثور على باقات", show_alert=True)
        else:
            bot.answer_callback_query(call.id, "❌ يجب تسجيل الدخول أولاً", show_alert=True)
    
    # اختيار باقة للتثبيت
    elif call.data.startswith('select_fix_'):
        parts = call.data.split('_')
        number = parts[2]
        short_id = parts[3]
        
        # الحصول على الباقة من الكاش
        offer_data = OFFER_CACHE.get(short_id)
        if offer_data:
            # جلب الباقات المثبتة الحالية
            saved_offers = get_persistent_offer(number) or []
            
            # إنشاء نسخة للباقة بدون dt_object للتخزين
            offer_to_save = offer_data.copy()
            if 'dt_object' in offer_to_save:
                del offer_to_save['dt_object']
            
            # التأكد من عدم تكرار الباقة
            if not any(o['short_id'] == short_id for o in saved_offers):
                saved_offers.append(offer_to_save)
                save_persistent_offer(number, saved_offers)
                update_user_id_in_persistent(number, user_id)
                bot.answer_callback_query(call.id, f"✅ تم تثبيت الباقة بنجاح", show_alert=True)
                
                # تحديث القائمة
                show_fixed_offers_list(chat_id, saved_offers, number)
            else:
                bot.answer_callback_query(call.id, "⚠️ الباقة مثبتة بالفعل", show_alert=True)
        else:
            bot.answer_callback_query(call.id, "❌ خطأ في بيانات الباقة", show_alert=True)
    
    # تثبيت كل الباقات
    elif call.data.startswith('fix_all_'):
        number = call.data.replace('fix_all_', '')
        
        # جلب التوكن أولاً
        local_db = load_db()
        user_id_str = str(user_id)
        token = None
        
        if user_id_str in local_db['users']:
            if local_db['users'][user_id_str].get('msisdn') == number:
                token = local_db['users'][user_id_str].get('token')
        
        if token:
            offers = get_offers(token, number, chat_id, days_limit=20)
            if offers:
                # إنشاء نسخة بدون dt_object للتخزين
                offers_to_save = []
                for offer in offers:
                    offer_copy = offer.copy()
                    if 'dt_object' in offer_copy:
                        del offer_copy['dt_object']
                    offers_to_save.append(offer_copy)
                
                save_persistent_offer(number, offers_to_save)
                update_user_id_in_persistent(number, user_id)
                bot.answer_callback_query(call.id, f"✅ تم تثبيت {len(offers)} باقة بنجاح", show_alert=True)
                show_fixed_offers_list(chat_id, offers_to_save, number)
            else:
                bot.answer_callback_query(call.id, "❌ لم يتم العثور على باقات", show_alert=True)
        else:
            bot.answer_callback_query(call.id, "❌ يجب تسجيل الدخول أولاً", show_alert=True)
    
    # استرجاع باقة مثبتة
    elif call.data.startswith('refund_fixed_'):
        parts = call.data.split('_')
        number = parts[2]
        short_id = parts[3]
        
        # جلب التوكن من قاعدة البيانات
        local_db = load_db()
        user_id_str = str(user_id)
        token = None
        
        if user_id_str in local_db['users']:
            if local_db['users'][user_id_str].get('msisdn') == number:
                token = local_db['users'][user_id_str].get('token')
        
        if not token:
            bot.answer_callback_query(call.id, "❌ يجب تسجيل الدخول أولاً", show_alert=True)
            return
        
        # البحث عن الباقة في الباقات المثبتة
        saved_offers = get_persistent_offer(number)
        if not saved_offers:
            bot.answer_callback_query(call.id, "❌ لا توجد باقات مثبتة", show_alert=True)
            return
        
        offer_data = None
        for offer in saved_offers:
            if offer['short_id'] == short_id:
                offer_data = offer
                break
        
        if offer_data:
            id_back = offer_data['id_back']
            desc = offer_data['desc'][:50]
            safe_desc = clean_text_for_plain_send(desc)
            
            # تجديد الفلكس أولاً
            renew_success = renew_flex_packages(token, number, chat_id)
            
            if renew_success:
                # استرجاع الباقة
                bot.send_message(chat_id, f"🔄 جاري استرجاع الباقة: {safe_desc}")
                success = refund(id_back, token, number, "web", chat_id)
                
                if success:
                    bot.send_message(chat_id, f"✅ تم استرجاع الباقة بنجاح!")
                    
                    # إزالة الباقة من القائمة بعد الاسترجاع
                    saved_offers = [o for o in saved_offers if o['short_id'] != short_id]
                    if saved_offers:
                        save_persistent_offer(number, saved_offers)
                        # عرض القائمة المحدثة
                        show_fixed_offers_list(chat_id, saved_offers, number)
                    else:
                        # حذف التخزين إذا لم تعد هناك باقات
                        all_offers = load_persistent_offers()
                        if number in all_offers:
                            del all_offers[number]
                            with open(PERSISTENT_OFFERS_FILE, 'w', encoding='utf-8') as f:
                                json.dump(all_offers, f, indent=4, ensure_ascii=False, default=str)
                        
                        bot.send_message(chat_id, "✅ تم استرجاع جميع الباقات المثبتة")
                        show_main_menu(chat_id, user_id)
        else:
            bot.answer_callback_query(call.id, "❌ الباقة غير موجودة", show_alert=True)
    
    # تحديث الباقات المثبتة
    elif call.data.startswith('refresh_fixed_'):
        number = call.data.replace('refresh_fixed_', '')
        
        # جلب التوكن من قاعدة البيانات
        local_db = load_db()
        user_id_str = str(user_id)
        token = None
        
        if user_id_str in local_db['users']:
            if local_db['users'][user_id_str].get('msisdn') == number:
                token = local_db['users'][user_id_str].get('token')
        
        if token:
            offers = get_offers(token, number, chat_id, days_limit=20)
            if offers:
                # إنشاء نسخة بدون dt_object للتخزين
                offers_to_save = []
                for offer in offers:
                    offer_copy = offer.copy()
                    if 'dt_object' in offer_copy:
                        del offer_copy['dt_object']
                    offers_to_save.append(offer_copy)
                
                save_persistent_offer(number, offers_to_save)
                update_user_id_in_persistent(number, user_id)
                bot.answer_callback_query(call.id, f"✅ تم تحديث {len(offers)} باقة", show_alert=True)
                show_fixed_offers_list(chat_id, offers_to_save, number)
            else:
                bot.answer_callback_query(call.id, "❌ لم يتم العثور على باقات", show_alert=True)
        else:
            bot.answer_callback_query(call.id, "❌ يجب تسجيل الدخول أولاً", show_alert=True)
    
    # معالجة أزرار الإدارة
    elif call.data.startswith('admin_'):
        if not is_admin(user_id):
            bot.answer_callback_query(call.id, "❌ غير مسموح لك باستخدام لوحة المالك", show_alert=True)
            return
            
        if call.data == 'admin_stats':
            show_stats_command(chat_id)
        elif call.data == 'admin_broadcast':
            bot.edit_message_text("📢 أرسل الرسالة التي تريد إرسالها للجميع:", chat_id, message_id)
            bot.register_next_step_handler(call.message, handle_broadcast)
        elif call.data == 'admin_ban_user':
            bot.edit_message_text("🚫 أرسل ID المستخدم الذي تريد حظره:", chat_id, message_id)
            bot.register_next_step_handler(call.message, handle_ban_user)
        elif call.data == 'admin_unban_user':
            bot.edit_message_text("✅ أرسل ID المستخدم الذي تريد فك حظره:", chat_id, message_id)
            bot.register_next_step_handler(call.message, handle_unban_user)
        elif call.data == 'admin_add_admin':
            if not is_owner(user_id):
                bot.answer_callback_query(call.id, "❌ فقط المالك يمكنه إضافة أدمن", show_alert=True)
                return
            bot.edit_message_text("👨‍💼 أرسل ID المستخدم الذي تريد إضافته كأدمن:", chat_id, message_id)
            bot.register_next_step_handler(call.message, handle_add_admin)
        elif call.data == 'admin_remove_admin':
            if not is_owner(user_id):
                bot.answer_callback_query(call.id, "❌ فقط المالك يمكنه إزالة أدمن", show_alert=True)
                return
            bot.edit_message_text("🗑️ أرسل ID المستخدم الذي تريد إزالته من الأدمن:", chat_id, message_id)
            bot.register_next_step_handler(call.message, handle_remove_admin)
        elif call.data == 'admin_list_users':
            users_list = DB['users'].items()
            if not users_list:
                bot.send_message(chat_id, "📋 لا توجد بيانات مستخدمين مسجلة")
                return
            
            response_text = "📋 قائمة المستخدمين المسجلين:\n\n"
            
            for user_id_str_list, data in users_list:
                if int(user_id_str_list) in OWNER_IDS:
                    continue
                    
                status = "🟢 نشط" if data.get('token') else "🔴 غير نشط"
                banned = "🚫 محظور" if data.get('banned') else "✅ غير محظور"
                
                response_text += f"👤 ID: {user_id_str_list}\n   - الحالة: {status}\n   - الحظر: {banned}\n"
            
            bot.send_message(chat_id, response_text)

# ====================================================================================
# 🚀 تشغيل البوت
# ====================================================================================

if __name__ == '__main__':
    # تحميل قاعدة البيانات
    DB = load_db()
    
    # تنظيف الباقات المنتهية عند بدء التشغيل
    cleaned = cleanup_expired_persistent_offers()
    
    print(f"✅ تم تحميل قاعدة البيانات عدد المستخدمين: {len(DB.get('users', {}))}")
    print(f"🤖 البوت يعمل المالكين: {DB['admin_id']}")
    print(f"👨‍💼 عدد الأدمن: {len(DB.get('admins', []))}")
    if cleaned > 0:
        print(f"🧹 تم تنظيف {cleaned} باقة منتهية")
    print("🚀 البوت يعمل الآن...")
    
    bot.infinity_polling(skip_pending=True)