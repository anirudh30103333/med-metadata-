import os
import bson
from pymongo import MongoClient

def restore_dump(dump_dir, host='localhost', port=27017):
    client = MongoClient(host, port)
    
    for db_name in os.listdir(dump_dir):
        db_path = os.path.join(dump_dir, db_name)
        if not os.path.isdir(db_path):
            continue
            
        db = client[db_name]
        print(f"Restoring database: {db_name}")
        
        for filename in os.listdir(db_path):
            if not filename.endswith('.bson'):
                continue
                
            collection_name = filename[:-5]
            collection = db[collection_name]
            
            filepath = os.path.join(db_path, filename)
            with open(filepath, 'rb') as f:
                data = f.read()
                
            docs = bson.decode_all(data)
            
            if docs:
                collection.drop()
                collection.insert_many(docs)
                print(f"  Restored {len(docs)} documents to {db_name}.{collection_name}")
            else:
                print(f"  No documents found in {filename}")

if __name__ == "__main__":
    dump_dir = r"c:\Users\aryan\Music\Codes\Metadata\OpenMDRServer\Code\Code\MetadataRegistryServices\dump"
    restore_dump(dump_dir)
