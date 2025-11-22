#!/usr/bin/env python3
"""
Test Redis connection for TrustCart AI Service
Run this to verify your Redis configuration works
"""
import asyncio
import os
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

async def test_redis_connection():
    """Test Redis connection with current configuration"""
    from app.services.cache import cache_service
    from app.utils.logger import logger
    
    print("\n🔍 Testing Redis Connection...")
    print(f"📍 REDIS_URL: {os.getenv('REDIS_URL', 'NOT SET')}")
    print(f"🔐 REDIS_PASSWORD: {'SET' if os.getenv('REDIS_PASSWORD') else 'NOT SET'}")
    print()
    
    if not cache_service.client:
        print("❌ Redis client not initialized")
        print("💡 Make sure REDIS_URL is set in your .env file")
        return False
    
    try:
        # Test 1: Ping
        print("Test 1: Pinging Redis...")
        response = await cache_service.client.ping()
        if response:
            print("✅ Ping successful!")
        else:
            print("❌ Ping failed")
            return False
        
        # Test 2: Set and Get
        print("\nTest 2: Setting a test key...")
        test_key = "tc:test:connection"
        test_value = "Hello from TrustCart! 🛒"
        
        await cache_service.client.set(test_key, test_value, ex=60)
        print(f"✅ Set key: {test_key}")
        
        print("\nTest 3: Getting the test key...")
        retrieved = await cache_service.client.get(test_key)
        if retrieved == test_value:
            print(f"✅ Retrieved value: {retrieved}")
        else:
            print(f"❌ Value mismatch! Expected: {test_value}, Got: {retrieved}")
            return False
        
        # Test 4: Delete
        print("\nTest 4: Deleting test key...")
        await cache_service.client.delete(test_key)
        print("✅ Key deleted")
        
        # Test 5: Check it's gone
        print("\nTest 5: Verifying deletion...")
        retrieved = await cache_service.client.get(test_key)
        if retrieved is None:
            print("✅ Key successfully deleted")
        else:
            print(f"❌ Key still exists: {retrieved}")
            return False
        
        # Test 6: Cache service methods
        print("\nTest 6: Testing cache service methods...")
        test_url = "https://example.com/test-product"
        test_data = {
            "product_url": test_url,
            "trust_score": 0.85,
            "test": True
        }
        
        success = await cache_service.set_analysis(test_url, test_data, max_reviews=10)
        if success:
            print("✅ Cache set_analysis works")
        else:
            print("❌ Cache set_analysis failed")
            return False
        
        cached = await cache_service.get_analysis(test_url, max_reviews=10)
        if cached and cached.get("trust_score") == 0.85:
            print("✅ Cache get_analysis works")
        else:
            print(f"❌ Cache get_analysis failed. Got: {cached}")
            return False
        
        await cache_service.delete_analysis(test_url, max_reviews=10)
        print("✅ Cache delete_analysis works")
        
        print("\n" + "="*50)
        print("🎉 ALL TESTS PASSED! Redis is working perfectly!")
        print("="*50)
        return True
        
    except Exception as e:
        print(f"\n❌ ERROR: {e}")
        print(f"Error type: {type(e).__name__}")
        import traceback
        traceback.print_exc()
        return False
    finally:
        # Cleanup
        await cache_service.close()

if __name__ == "__main__":
    success = asyncio.run(test_redis_connection())
    exit(0 if success else 1)

