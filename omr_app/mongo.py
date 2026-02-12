from pymongo import MongoClient

client = MongoClient("mongodb://localhost:27017/")
db = client["omr_database"]
omr_collection = db["omr_results"]
