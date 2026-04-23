const fs = require('fs');
const { BSON } = require('bson');
const { MongoClient } = require('mongodb');

async function restoreCollection(db, name, filepath) {
    console.log(`Restoring ${name} from ${filepath}...`);
    try {
        const buffer = fs.readFileSync(filepath);
        let index = 0;
        const docs = [];
        
        while (index < buffer.length) {
            const size = buffer.readInt32LE(index);
            const doc = BSON.deserialize(buffer.slice(index, index + size));
            docs.push(doc);
            index += size;
        }
        
        if (docs.length > 0) {
            const collection = db.collection(name);
            await collection.deleteMany({});
            await collection.insertMany(docs);
            console.log(`Restored ${docs.length} documents into ${name}`);
        } else {
            console.log(`No documents found in ${filepath}`);
        }
    } catch (err) {
        console.error(`Error restoring ${name}:`, err);
    }
}

async function run() {
    const client = new MongoClient('mongodb://127.0.0.1:27017');
    try {
        await client.connect();
        console.log('Connected to MongoDB');

        // Restore ACL
        const aclDb = client.db('ACL');
        const aclDir = 'E:/Meta_Data/OpenMDRServer/Code/Code/MetadataRegistryServices/dump/ACL';
        await restoreCollection(aclDb, 'acls', `${aclDir}/acls.bson`);
        await restoreCollection(aclDb, 'groups', `${aclDir}/groups.bson`);
        await restoreCollection(aclDb, 'roles', `${aclDir}/roles.bson`);
        await restoreCollection(aclDb, 'users', `${aclDir}/users.bson`);

        // Restore MDR
        const mdrDb = client.db('MDR');
        const mdrDir = 'E:/Meta_Data/OpenMDRServer/Code/Code/MetadataRegistryServices/dump/MDR';
        await restoreCollection(mdrDb, 'bloodreports', `${mdrDir}/bloodreports.bson`);

    } finally {
        await client.close();
        console.log('Done restoring BSON files.');
    }
}

run().catch(console.dir);
