import cloudscraper
import json
import re
import requests
import time
import hashlib
from datetime import datetime
import pytz
import sys


# === CONFIG ===
USERNAME = "otpwork122"
PASSWORD = "otpwork122"
BASE_URL = "https://d-group.stats.direct/rest/sms"
PER_PAGE = 1000
LAST_ID = 0

TELEGRAM_BOT_TOKEN = "8340428366:AAFqikhO4WBbXEd6VBGn-wfmFUhXS14Yvv4"
TELEGRAM_CHAT_IDS = ["-1002959752593"]
FLAG_API_URL = "https://siyamahmmed.shop/flag.php"
BUTTON_URL = "https://t.me/+TI2hn4jwkR81N2Zk"

CACHE_FILE = "sent_messages.json"
REFRESH_INTERVAL = 10  # seconds (increased to avoid rate limiting)

# === GLOBAL STATE ===
sent_ids = {}
flag_data = {}


# === HELPER FUNCTIONS ===

def load_cache():
    """Load previously sent message IDs from cache."""
    global sent_ids
    try:
        if __import__('os').path.exists(CACHE_FILE):
            with open(CACHE_FILE, 'r') as f:
                sent_ids = json.load(f)
    except Exception as e:
        print(f"❌ Cache load error: {e}")
        sent_ids = {}


def save_cache():
    """Save sent message IDs to cache."""
    try:
        with open(CACHE_FILE, 'w') as f:
            json.dump(sent_ids, f, indent=2)
    except Exception as e:
        print(f"❌ Cache save error: {e}")


def load_flag_data():
    """Fetch flag data from API."""
    global flag_data
    try:
        response = requests.get(FLAG_API_URL, timeout=10)
        if response.status_code == 200:
            flag_data = response.json()
            print(f"✅ Loaded {len(flag_data)} country flags")
    except Exception as e:
        print(f"❌ Flag API error: {e}")


def decodeMessage(message):
    """Removes null bytes and control chars, then trims whitespace."""
    if not message:
        return ''
    
    # Handle null-separated characters (remove null bytes between chars)
    message = message.replace('\x00', '')
    
    # Remove control characters except newlines and tabs
    message = re.sub(r'[\x00-\x08\x0B\x0C\x0E-\x1F]', '', message)
    
    return message.strip()


def extractOTP(message):
    """Extracts a 4-8 digit OTP from the message."""
    if not message:
        return "N/A"
    
    clean = message.lower()
    
    # Pattern 1: code/otp/pin followed by digits
    match = re.search(r'(?:code|otp|pin|password)[^\d]{0,10}(\d{3,8})(?:[-\s]?)(\d{2,8})?', clean, re.IGNORECASE)
    if match:
        return match.group(1) + (match.group(2) or '')
    
    # Pattern 2: XXX-XXX format
    match = re.search(r'\b(\d{3})[-\s](\d{3,6})\b', clean)
    if match:
        return match.group(1) + match.group(2)
    
    # Pattern 3: 4-8 digit code
    match = re.search(r'\b(\d{4,8})\b', clean)
    if match:
        return match.group(1)
    
    # Pattern 4: # symbol followed by digits
    match = re.search(r'#\s?(\d{4,8})', clean)
    if match:
        return match.group(1)
    
    return "N/A"


def getCountryFlag(number, flag_data):
    """Get country flag and name from phone number."""
    if not number:
        return {'emoji': '🌍', 'name': 'Unknown'}
    
    for flag in flag_data:
        code = flag['code'].replace(' ', '').replace('+', '')
        if number.startswith(code):
            return {'emoji': flag['emoji'], 'name': flag['name']}
    
    return {'emoji': '🌍', 'name': 'Unknown'}


def maskPhoneNumber(number):
    """Mask phone number with special style."""
    if len(number) >= 9:
        return number[:5] + '⁕⁕⁕⁕' + number[-4:]
    return number


def toBoldUnicode(text):
    """Convert text to bold Unicode."""
    normal = 'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789'
    bold = '𝐀𝐁𝐂𝐃𝐄𝐅𝐆𝐇𝐈𝐉𝐊𝐋𝐌𝐍𝐎𝐏𝐐𝐑𝐒𝐓𝐔𝐕𝐖𝐗𝐘𝐙𝐚𝐛𝐜𝐝𝐞𝐟𝐠𝐡𝐢𝐣𝐤𝐥𝐦𝐧𝐨𝐩𝐪𝐫𝐬𝐭𝐮𝐯𝐰𝐱𝐲𝐳𝟎𝟏𝟐𝟑𝟒𝟓𝟔𝟕𝟖𝟗'
    
    trans_table = str.maketrans(normal, bold)
    return text.translate(trans_table)


def convertToBDTime(timeStr):
    """Converts UTC time to Asia/Dhaka timezone."""
    if not timeStr:
        return ''
    try:
        utc_dt = datetime.strptime(timeStr, '%Y-%m-%d %H:%M:%S')
        utc_dt = pytz.timezone('UTC').localize(utc_dt)
        bd_tz = pytz.timezone('Asia/Dhaka')
        bd_dt = utc_dt.astimezone(bd_tz)
        return bd_dt.strftime('%Y-%m-%d %H:%M:%S')
    except Exception as e:
        return timeStr


def formatOTPMessage(message_data, flag_data):
    """Format message for Telegram with stylish design."""
    otp = extractOTP(message_data['message'])
    platform = message_data['platform']
    time_bd = message_data['time']
    country_data = getCountryFlag(message_data['number'], flag_data)
    flag_emoji = country_data['emoji']
    country_name = country_data['name']
    masked_number = maskPhoneNumber(message_data['number'])
    msg_text = message_data['message'].replace('<', '&lt;').replace('>', '&gt;').replace('&', '&amp;')
    
    bold_country = toBoldUnicode(country_name)
    bold_platform = toBoldUnicode(platform)
    bold_otp = toBoldUnicode(otp) if otp != "N/A" else otp
    
    message = (
        f"🔔 {flag_emoji} {bold_country} {bold_platform} <b>𝐎𝐓𝐏 𝐑𝐞𝐜𝐞𝐢𝐯𝐞𝐝...</b>\n\n"
        f"<blockquote>🕰 <b>Time:</b> {time_bd}</blockquote>\n"
        f"<blockquote>🌍 <b>Country:</b> {flag_emoji} {country_name}</blockquote>\n"
        f"<blockquote>📱 <b>Service:</b> {platform}</blockquote>\n"
        f"<blockquote>📞 <b>Number:</b> {masked_number}</blockquote>\n"
        f"<blockquote>🔑 <b>OTP:</b> <code>{bold_otp}</code></blockquote>\n"
        f"<blockquote>✉️ <b>Message:</b>\n{msg_text}</blockquote>"
    )
    
    return message


def sendTelegramMessage(message):
    """Send message to Telegram."""
    for chat_id in TELEGRAM_CHAT_IDS:
        url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage"
        
        inline_keyboard = {
            'inline_keyboard': [
                [
                    {'text': '𝐍𝐔𝐌𝐁𝐄𝐑 𝐂𝐇𝐀𝐍𝐍𝐄𝐋', 'url': BUTTON_URL}
                ]
            ]
        }
        
        payload = {
            'chat_id': chat_id,
            'text': message,
            'parse_mode': 'HTML',
            'reply_markup': json.dumps(inline_keyboard)
        }
        
        try:
            response = requests.post(url, json=payload, timeout=10)
            if response.status_code == 200:
                print(f"✅ Message sent to {chat_id}")
            else:
                print(f"❌ Telegram error: {response.status_code}")
        except Exception as e:
            print(f"❌ Telegram send error: {e}")


def fetch_sms():
    """Fetch SMS messages from API."""
    session = cloudscraper.create_scraper()
    session.auth = (USERNAME, PASSWORD)
    
    params = {
        'page': 1,
        'per-page': PER_PAGE
    }
    
    if LAST_ID > 0:
        params['id'] = LAST_ID
    
    try:
        response = session.get(BASE_URL, params=params, timeout=30)
        
        if response.status_code != 200:
            print(f"❌ HTTP Error: {response.status_code}")
            return []
        
        data = response.json()
        
        # Handle if response is a list directly
        if isinstance(data, list):
            return data if data else []
        
        # Handle if response is a dict with 'messages' key
        if isinstance(data, dict):
            messages = data.get('messages', [])
            if isinstance(messages, list) and len(messages) > 0:
                return messages
            return []
        
        return []
    
    except Exception as e:
        print(f"❌ Fetch error: {str(e)}")
        return []


def normalize_message(msg):
    """Convert API response to standard format."""
    return {
        'id': msg.get('id', ''),
        'number': msg.get('destination_addr', ''),
        'platform': msg.get('source_addr', ''),
        'time': msg.get('start_stamp', ''),
        'message': decodeMessage(msg.get('short_message', '')),
        'otp': extractOTP(msg.get('short_message', ''))
    }


def process_messages(messages):
    """Process and forward new messages."""
    new_count = 0
    
    for raw_msg in messages:
        # Normalize message to standard format
        msg = normalize_message(raw_msg)
        
        # Validate message has required fields
        if not msg.get('number') or not msg.get('time') or not msg.get('platform'):
            print(f"⚠️  Skipping incomplete message: {msg}")
            continue
        
        # Create unique key
        unique_key = hashlib.sha1(
            f"{msg['number']}{msg['time']}{msg['platform']}".encode()
        ).hexdigest()
        
        # Skip if already sent
        if unique_key in sent_ids:
            continue
        
        # Format and send
        formatted_msg = formatOTPMessage(msg, flag_data)
        sendTelegramMessage(formatted_msg)
        
        sent_ids[unique_key] = True
        new_count += 1
        print(f"📨 Forwarded: {msg['number']} | OTP: {msg['otp']}")
    
    if new_count > 0:
        save_cache()
        print(f"✅ {new_count} new message(s) forwarded!")
    else:
        print("⏳ No new messages")
    
    return new_count


def main_loop():
    """Main refresh loop."""
    print("🚀 SMS OTP Forwarder Started")
    print(f"📍 Auto-refresh interval: {REFRESH_INTERVAL} seconds")
    print("=" * 50)
    
    load_cache()
    load_flag_data()
    
    try:
        while True:
            print(f"\n⏱️  Checking... [{datetime.now().strftime('%H:%M:%S')}]")
            
            messages = fetch_sms()
            if messages:
                process_messages(messages)
            
            time.sleep(REFRESH_INTERVAL)
    
    except KeyboardInterrupt:
        print("\n\n❌ Script stopped by user")
        save_cache()
        sys.exit(0)
    except Exception as e:
        print(f"\n\n❌ Fatal error: {e}")
        save_cache()
        sys.exit(1)


if __name__ == "__main__":
    main_loop()