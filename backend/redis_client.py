
import os
import hashlib

from dotenv import load_dotenv
from upstash_redis import Redis


load_dotenv()


# Connect to Upstash Redis
def get_redis_client():

    redis_url = os.getenv("UPSTASH_REDIS_REST_URL")
    redis_token = os.getenv("UPSTASH_REDIS_REST_TOKEN")

    if not redis_url or not redis_token:
        raise ValueError("Upstash Redis credentials are missing")

    return Redis(
        url=redis_url,
        token=redis_token
    )


# Generate a unique cache key
def create_cache_key(file_id, question):

    question = " ".join(question.lower().split())

    key_data = file_id + ":" + question

    key_hash = hashlib.sha256(
        key_data.encode("utf-8")
    ).hexdigest()

    return "business_agent:" + key_hash


# Get an answer from Redis cache
def get_cached_answer(cache_key):

    try:

        redis = get_redis_client()

        return redis.get(cache_key)

    except Exception as error:

        print("Redis cache read error:", error)

        return None


# Store an answer in Redis cache
def cache_answer(cache_key, answer):

    try:

        redis = get_redis_client()

        redis.set(
            cache_key,
            answer,
            ex=3600
        )

        return True

    except Exception as error:

        print("Redis cache write error:", error)

        return False
