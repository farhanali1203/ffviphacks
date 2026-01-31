from flask import Flask, request, jsonify
import asyncio
from Crypto.Cipher import AES
from Crypto.Util.Padding import pad
import binascii
import aiohttp
import requests
import json
import like_pb2
import uid_generator_pb2
import visit_count_pb2
from google.protobuf.message import DecodeError
from collections import OrderedDict
import urllib3
import traceback

# Disable SSL warnings for requests
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

app = Flask(__name__)

# ✅ Valid API keys
VALID_API_KEYS = {
    "PapajiFarhan"  # don't change warna api nhi chalega
}

# 🔢 Like limit tracking
daily_limit = 2000
used_count = 0


def load_tokens(region):
    try:
        if region == "IND":
            with open("token_ind.json", "r") as f:
                tokens = json.load(f)
        elif region in {"BR", "US", "SAC", "NA"}:
            with open("token_br.json", "r") as f:
                tokens = json.load(f)
        else:
            with open("token_bd.json", "r") as f:
                tokens = json.load(f)
        return tokens
    except Exception as e:
        app.logger.error(f"Error loading tokens for region {region}: {e}")
        return None


def encrypt_message(plaintext):
    try:
        key = b'Yg&tc%DEuh6%Zc^8'
        iv = b'6oyZDr22E3ychjM%'
        cipher = AES.new(key, AES.MODE_CBC, iv)
        padded_message = pad(plaintext, AES.block_size)
        encrypted_message = cipher.encrypt(padded_message)
        return binascii.hexlify(encrypted_message).decode('utf-8')
    except Exception as e:
        app.logger.error(f"Error encrypting message: {e}")
        return None


def create_protobuf_message(user_id, region):
    try:
        message = like_pb2.like()
        message.uid = int(user_id)
        message.region = region
        return message.SerializeToString()
    except Exception as e:
        app.logger.error(f"Error creating protobuf message: {e}")
        return None


async def send_request(encrypted_uid, token, url):
    try:
        edata = bytes.fromhex(encrypted_uid)
        headers = {
            "User-Agent": "Dalvik/2.1.0 (Linux; U; Android 9; ASUS_Z01QD Build/PI)",
            "Connection": "Keep-Alive",
            "Accept-Encoding": "gzip",
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/x-www-form-urlencoded",
            "Expect": "100-continue",
            "X-Unity-Version": "2018.4.11f1",
            "X-GA": "v1 1",
            "ReleaseVersion": "OB51"
        }
        async with aiohttp.ClientSession() as session:
            async with session.post(url, data=edata, headers=headers, ssl=False) as response:
                return await response.text()
    except Exception as e:
        app.logger.error(f"Exception in send_request: {e}")
        return None


async def send_multiple_requests(uid, region, url):
    try:
        protobuf_message = create_protobuf_message(uid, region)
        if protobuf_message is None:
            return None
        encrypted_uid = encrypt_message(protobuf_message)
        if encrypted_uid is None:
            return None
        tokens = load_tokens(region)
        if tokens is None or len(tokens) == 0:
            app.logger.error(f"No tokens found for region {region}")
            return None
        tasks = []
        for i in range(min(100, len(tokens))):  # Use available tokens
            token = tokens[i % len(tokens)]["token"]
            tasks.append(send_request(encrypted_uid, token, url))
        results = await asyncio.gather(*tasks, return_exceptions=True)
        return results
    except Exception as e:
        app.logger.error(f"Exception in send_multiple_requests: {e}")
        return None


def create_protobuf(uid):
    try:
        message = uid_generator_pb2.uid_generator()
        message.saturn_ = int(uid)
        message.garena = 1
        return message.SerializeToString()
    except ValueError as e:
        app.logger.error(f"Invalid UID format: {uid}. Error: {e}")
        raise ValueError(f"Invalid UID format: {uid}. Must be a numeric value.")
    except Exception as e:
        app.logger.error(f"Error creating uid protobuf: {e}")
        raise Exception(f"Failed to create protobuf for UID: {uid}")


def enc(uid):
    try:
        protobuf_data = create_protobuf(uid)
        if protobuf_data is None:
            return None
        encrypted = encrypt_message(protobuf_data)
        if encrypted is None:
            raise Exception("Encryption failed")
        return encrypted
    except Exception as e:
        app.logger.error(f"Error in enc function: {e}")
        return None


def get_region_url(region, endpoint="GetPlayerPersonalShow"):
    """Get the correct URL based on region and endpoint"""
    if endpoint == "GetPlayerPersonalShow":
        if region == "IND":
            return "https://client.ind.freefiremobile.com/GetPlayerPersonalShow"
        elif region in {"BR", "US", "SAC", "NA"}:
            return "https://client.us.freefiremobile.com/GetPlayerPersonalShow"
        else:
            return "https://clientbp.ggblueshark.com/GetPlayerPersonalShow"
    elif endpoint == "LikeProfile":
        if region == "IND":
            return "https://client.ind.freefiremobile.com/LikeProfile"
        elif region in {"BR", "US", "SAC", "NA"}:
            return "https://client.us.freefiremobile.com/LikeProfile"
        else:
            return "https://clientbp.ggblueshark.com/LikeProfile"


def make_request(encrypted_uid, region, token):
    try:
        url = get_region_url(region, "GetPlayerPersonalShow")
        
        if not encrypted_uid:
            app.logger.error("No encrypted UID provided")
            return None
            
        edata = bytes.fromhex(encrypted_uid)
        headers = {
            "User-Agent": "Dalvik/2.1.0 (Linux; U; Android 9; ASUS_Z01QD Build/PI)",
            "Connection": "Keep-Alive",
            "Accept-Encoding": "gzip",
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/x-www-form-urlencoded",
            "Expect": "100-continue",
            "X-Unity-Version": "2018.4.11f1",
            "X-GA": "v1 1",
            "ReleaseVersion": "OB51"
        }
        
        response = requests.post(url, data=edata, headers=headers, verify=False, timeout=10)
        
        if response.status_code != 200:
            app.logger.error(f"HTTP Error: {response.status_code}")
            return None
            
        if not response.content:
            app.logger.error("Empty response received")
            return None
            
        # Try to parse the protobuf
        decoded = visit_count_pb2.Info()
        try:
            decoded.ParseFromString(response.content)
            return decoded
        except DecodeError as e:
            app.logger.error(f"Protobuf DecodeError: {e}")
            return None
            
    except requests.exceptions.Timeout:
        app.logger.error("Request timeout")
        return None
    except requests.exceptions.ConnectionError:
        app.logger.error("Connection error")
        return None
    except Exception as e:
        app.logger.error(f"Error in make_request: {e}")
        return None


@app.route('/like', methods=['GET'])
def handle_requests():
    global used_count

    # ✅ API key check
    api_key = request.args.get("key")
    if api_key not in VALID_API_KEYS:
        result = OrderedDict([
            ("error", "Invalid or missing API key"),
            ("status", 3)
        ])
        return app.response_class(
            response=json.dumps(result, separators=(',', ':')),
            status=401,
            mimetype='application/json'
        )

    uid = request.args.get("uid")
    region = request.args.get("region", "").upper()
    
    if not uid:
        return {"error": "UID is required"}, 400
    if not region:
        return {"error": "Region is required"}, 400
        
    # Validate UID is numeric
    try:
        int(uid)
    except ValueError:
        return {"error": "UID must be a numeric value"}, 400

    try:
        # Get tokens
        tokens = load_tokens(region)
        if not tokens:
            return {"error": f"No tokens available for region {region}"}, 500
            
        # Encrypt UID first (this will raise proper exceptions if UID is invalid)
        encrypted_uid = enc(uid)
        if encrypted_uid is None:
            return {"error": "Failed to encrypt UID. Please check UID format."}, 400
        
        # Try each token until one works
        before = None
        working_token = None
        
        for token_data in tokens:
            token = token_data['token']
            
            # Try to get initial info
            before = make_request(encrypted_uid, region, token)
            if before is not None and before.AccountInfo:
                working_token = token
                break
                
        if before is None or not before.AccountInfo:
            return {"error": "Failed to get player info. The UID may not exist or tokens may be expired."}, 500
            
        before_like = before.AccountInfo.Likes
        
        # Get URL for liking
        url = get_region_url(region, "LikeProfile")
        
        # Send like requests
        results = asyncio.run(send_multiple_requests(uid, region, url))
        
        # Get final info using the same working token
        after = make_request(encrypted_uid, region, working_token)
        if after is None:
            return {"error": "Failed to get final info"}, 500
            
        after_like = after.AccountInfo.Likes
        like_given = after_like - before_like
        
        status = 1 if like_given > 0 else 2

        # ✅ Count only when successful (status == 1)
        if status == 1:
            used_count += 1

        remaining = max(daily_limit - used_count, 0)

        result = OrderedDict([
            ("LikesGivenByAPI", like_given),
            ("LikesafterCommand", after_like),
            ("LikesbeforeCommand", before_like),
            ("PlayerNickname", after.AccountInfo.PlayerNickname),
            ("Level", after.AccountInfo.Levels),
            ("Region", after.AccountInfo.PlayerRegion),
            ("UID", after.AccountInfo.UID),
            ("status", status),
            ("daily_limit", daily_limit),
            ("used", used_count),
            ("remaining", remaining)
        ])

        return app.response_class(
            response=json.dumps(result, separators=(',', ':')),
            status=200,
            mimetype='application/json'
        )

    except ValueError as e:
        # Specific handling for UID format errors
        return {"error": str(e)}, 400
    except Exception as e:
        app.logger.error(f"Error in /like endpoint: {e}")
        app.logger.error(traceback.format_exc())  # Log full traceback
        return {"error": f"Internal server error: {str(e)}"}, 500


# 🆕 /remain endpoint
@app.route('/remain', methods=['GET'])
def remain_info():
    global used_count

    remaining = max(daily_limit - used_count, 0)
    data = {
        "daily_limit": daily_limit,
        "remaining": remaining,
        "used": used_count,
        "reset_info": "4:00 AM IST"
    }
    return jsonify(data)


# 🆕 Health check endpoint
@app.route('/health', methods=['GET'])
def health_check():
    return {"status": "ok", "message": "API is running"}, 200


if __name__ == '__main__':
    app.run(debug=True, use_reloader=False)