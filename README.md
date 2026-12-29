# SEG2102 – Database Management Systems Final Assessment

## 1. Project Overview

This project focuses on the design and implementation of a University Course Registration System using CockroachDB and MongoDB.

The system manages student information, course information, and course registration records. Both database systems are prepared with different dataset sizes to support database operations and further performance testing.

## 2. Database Technologies

The project uses the following database technologies:

- **CockroachDB:** Relational database management system.
- **MongoDB:** NoSQL document-oriented database.
- **MongoDB Compass:** Graphical interface for managing MongoDB databases.
- **DBeaver:** Database management and SQL execution tool.

## 3. Dataset Information

Three different dataset sizes are prepared for testing.

| Dataset | Students | Courses | Registrations |
|---|---:|---:|---:|
| Original | 3 | 3 | 3 |
| Small | 1,000 | 100 | 5,000 |
| Medium | 5,000 | 250 | 25,000 |
| Large | 10,000 | 500 | 50,000 |

**CockroachDB:** 12 tables containing 96,859 rows in total.

**MongoDB:**
- Original database: 9 documents.
- Test database: 96,850 documents across 9 collections.

## 4. Repository Structure

```text
SEG2102-Database-Management-System/
│
├── README.md
│
├── CockroachDB/
│   ├── Data/
│   ├── Implemention_script/
│   ├── Schema/
│   ├── Validation_script/
│   └── Execution Evidence/
│
├── MongoDB/
│   ├── Data/
│   └── Execution Evidence/
│
├── Benchmark Results/
│   ├── Source Code/
│   ├── Execution Screenshots/
│   ├── Database Results/
│   ├── Performance Charts/
│   ├── CockroachDB_vs_MongoDB_Benchmark_Report.docx
│   ├── Benchmark_Analysis_and_Charts.xlsx
│   └── README.md
│
├── Original_dataset/
│   ├── large_dataset/
│   ├── medium_dataset/
│   ├── small_dataset/
│
├── ERD/
│
└── Database-Architecture/
```

## 5. CockroachDB

The CockroachDB section contains:

- Database schema and table definitions.
- SQL data files for Original, Small, Medium, and Large datasets.
- Database implementation SQL scripts.
- Data validation SQL scripts.
- Execution Evidence showing database connection, table creation, SQL execution, and dataset record count verification.

The database consists of 12 tables, including primary keys, foreign keys, and unique constraints.

## 6. MongoDB

The MongoDB section contains:

- Original database backup.
- Test database backup.
- Execution Evidence showing database connection, database and collection creation, data import, and document count verification.

The original and test databases are maintained separately.

## 7. Database Design Documentation

The repository also includes:

- Entity Relationship Diagram (ERD).
- Database Architecture documentation.

These documents describe the database structure and relationships within the University Course Registration System.

## 8. Benchmark Results

The Benchmark Results folder contains the Python benchmark source code, actual execution screenshots, SQL query results, performance charts, and Excel analysis.

The benchmark compares CockroachDB and MongoDB using INSERT, SELECT, UPDATE, DELETE, and JOIN_AGGREGATION operations across Small, Medium, and Large datasets.

## 9. Database Restoration

### CockroachDB

1. Create a database.
2. Execute the schema SQL file.
3. Import the student and course data first.
4. Import the registration data after the parent tables.
5. Execute validation queries to verify the records.

### MongoDB

The original and test database backups are provided separately. They can be restored using MongoDB Database Tools (`mongorestore`).

## 10. Project Purpose

This repository provides the database design, implementation files, datasets, backup files, execution evidence, benchmark results, and supporting documentation for the SEG2102 Database Management Systems Final Assessment.

It also serves as a shared resource for database restoration, implementation, validation, and performance testing.

## 11. Project flow

This will show how we process our result.
First we will write a code in python to run all small, medium and large dataset outcome in the same time

import time
import uuid
import statistics

import psycopg2
from pymongo import MongoClient
import numpy as np


# ==========================================
# 1. DATABASE CONNECTION SETTINGS
# ==========================================

COCKROACH_CONFIG = {
    "host": "localhost",
    "port": 26257,
    "dbname": "defaultdb",
    "user": "root",
    "password": "",
    "sslmode": "disable"
}

MONGO_URI = "mongodb://localhost:27017"
MONGO_DATABASE = "university_registration_test"

DATASETS = ["small", "medium", "large"]
REPETITIONS = 3


# ==========================================
# 2. HELPER FUNCTIONS
# ==========================================

def measure(function):
    start = time.perf_counter()
    result = function()
    duration = (time.perf_counter() - start) * 1000
    return duration, result


def generate_id():
    return "T" + uuid.uuid4().hex[:9].upper()


def calculate_metrics(times):

    total = sum(times)

    return {
        "total_operations": len(times),
        "total_duration_ms": total,
        "throughput": len(times) / (total / 1000),
        "avg_latency_ms": statistics.mean(times),
        "p95_latency_ms": float(np.percentile(times, 95))
    }


# ==========================================
# 3. COCKROACHDB TEST
# ==========================================

def test_cockroach(conn, dataset):

    students = dataset + "_students"
    courses = dataset + "_courses"
    registrations = dataset + "_registrations"

    results = {
        "INSERT": [],
        "SELECT": [],
        "UPDATE": [],
        "DELETE": [],
        "JOIN_AGGREGATION": []
    }

    for i in range(REPETITIONS):

        sid = generate_id()

        # INSERT
        def insert():
            with conn.cursor() as cur:
                cur.execute(
                    f"""
                    INSERT INTO public.{students}
                    VALUES (%s, %s, %s, %s)
                    """,
                    (
                        sid,
                        "Benchmark Student",
                        sid + "@test.com",
                        "Benchmark Programme"
                    )
                )
            conn.commit()

        duration, _ = measure(insert)
        results["INSERT"].append(duration)

        # SELECT
        def select():
            with conn.cursor() as cur:
                cur.execute(
                    f"""
                    SELECT * FROM public.{students}
                    WHERE student_id = %s
                    """,
                    (sid,)
                )
                row = cur.fetchone()

                if row is None:
                    raise Exception("Student not found")

        duration, _ = measure(select)
        results["SELECT"].append(duration)

        # UPDATE
        def update():
            with conn.cursor() as cur:
                cur.execute(
                    f"""
                    UPDATE public.{students}
                    SET programme = %s
                    WHERE student_id = %s
                    """,
                    ("Updated Programme", sid)
                )
            conn.commit()

        duration, _ = measure(update)
        results["UPDATE"].append(duration)

        # DELETE
        def delete():
            with conn.cursor() as cur:
                cur.execute(
                    f"""
                    DELETE FROM public.{students}
                    WHERE student_id = %s
                    """,
                    (sid,)
                )
            conn.commit()

        duration, _ = measure(delete)
        results["DELETE"].append(duration)

    # JOIN
    def join_query():
        with conn.cursor() as cur:
            cur.execute(
                f"""
                SELECT
                    r.registration_id,
                    s.student_name,
                    c.course_name
                FROM public.{registrations} r
                JOIN public.{students} s
                    ON r.student_id = s.student_id
                JOIN public.{courses} c
                    ON r.course_id = c.course_id
                ORDER BY r.registration_id
                LIMIT 100
                """
            )
            cur.fetchall()

    for _ in range(REPETITIONS):
        duration, _ = measure(join_query)
        results["JOIN_AGGREGATION"].append(duration)

    return results


# ==========================================
# 4. MONGODB TEST
# ==========================================

def test_mongodb(db, dataset):

    students = db[dataset + "_students"]
    courses = dataset + "_courses"
    registrations = db[dataset + "_registrations"]

    results = {
        "INSERT": [],
        "SELECT": [],
        "UPDATE": [],
        "DELETE": [],
        "JOIN_AGGREGATION": []
    }

    for i in range(REPETITIONS):

        sid = generate_id()

        document = {
            "student_id": sid,
            "student_name": "Benchmark Student",
            "email": sid + "@test.com",
            "programme": "Benchmark Programme"
        }

        # INSERT
        duration, _ = measure(
            lambda: students.insert_one(document)
        )
        results["INSERT"].append(duration)

        # SELECT
        def select():
            if students.find_one({"student_id": sid}) is None:
                raise Exception("Student not found")

        duration, _ = measure(select)
        results["SELECT"].append(duration)

        # UPDATE
        def update():
            students.update_one(
                {"student_id": sid},
                {"$set": {"programme": "Updated Programme"}}
            )

        duration, _ = measure(update)
        results["UPDATE"].append(duration)

        # DELETE
        def delete():
            students.delete_one({"student_id": sid})

        duration, _ = measure(delete)
        results["DELETE"].append(duration)

    # JOIN equivalent using MongoDB aggregation
    pipeline = [
        {"$sort": {"registration_id": 1}},
        {"$limit": 100},
        {
            "$lookup": {
                "from": dataset + "_students",
                "localField": "student_id",
                "foreignField": "student_id",
                "as": "student"
            }
        },
        {"$unwind": "$student"},
        {
            "$lookup": {
                "from": courses,
                "localField": "course_id",
                "foreignField": "course_id",
                "as": "course"
            }
        },
        {"$unwind": "$course"}
    ]

    def aggregation():
        list(registrations.aggregate(pipeline))

    for _ in range(REPETITIONS):
        duration, _ = measure(aggregation)
        results["JOIN_AGGREGATION"].append(duration)

    return results


# ==========================================
# 5. SAVE RESULTS TO COCKROACHDB
# ==========================================

def save_results(conn, all_results):

    with conn.cursor() as cur:

        for database, dataset, operation, times in all_results:

            metrics = calculate_metrics(times)

            cur.execute(
                """
                INSERT INTO public.benchmark_results (
                    database_name,
                    dataset_size,
                    operation,
                    concurrency,
                    repetition,
                    total_operations,
                    total_duration_ms,
                    throughput,
                    avg_latency_ms,
                    p95_latency_ms
                )
                VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
                """,
                (
                    database,
                    dataset,
                    operation,
                    1,
                    REPETITIONS,
                    metrics["total_operations"],
                    metrics["total_duration_ms"],
                    metrics["throughput"],
                    metrics["avg_latency_ms"],
                    metrics["p95_latency_ms"]
                )
            )

    conn.commit()


# ==========================================
# 6. MAIN PROGRAM
# ==========================================

def main():

    print("=" * 55)
    print("DATABASE BENCHMARK")
    print("CockroachDB vs MongoDB")
    print("=" * 55)

    conn = None
    client = None

    try:

        print("\nConnecting to CockroachDB...")

        conn = psycopg2.connect(**COCKROACH_CONFIG)

        print("CockroachDB: CONNECTED")

        print("\nConnecting to MongoDB...")

        client = MongoClient(
            MONGO_URI,
            serverSelectionTimeoutMS=5000
        )

        client.admin.command("ping")

        db = client[MONGO_DATABASE]

        print("MongoDB: CONNECTED")

        all_results = []

        for dataset in DATASETS:

            print("\n" + "=" * 55)
            print("DATASET:", dataset.upper())
            print("=" * 55)

            # CockroachDB
            print("\nTesting CockroachDB...")

            cr_results = test_cockroach(conn, dataset)

            for operation, times in cr_results.items():

                all_results.append(
                    ("CockroachDB", dataset, operation, times)
                )

                print(
                    operation,
                    "Average:",
                    round(statistics.mean(times), 3),
                    "ms"
                )

            # MongoDB
            print("\nTesting MongoDB...")

            mongo_results = test_mongodb(db, dataset)

            for operation, times in mongo_results.items():

                all_results.append(
                    ("MongoDB", dataset, operation, times)
                )

                print(
                    operation,
                    "Average:",
                    round(statistics.mean(times), 3),
                    "ms"
                )

        print("\nSaving results...")

        save_results(conn, all_results)

        print("\n" + "=" * 55)
        print("BENCHMARK COMPLETED SUCCESSFULLY")
        print("=" * 55)

        print("Results saved to:")
        print("CockroachDB -> public.benchmark_results")

    finally:

        if conn:
            conn.close()

        if client:
            client.close()


if __name__ == "__main__":
    main()


Then this is our code 
Then it will run all result third time to make sure our result accurately 

<img width="1224" height="1178" alt="IMG_5054" src="https://github.com/user-attachments/assets/6bc0aab8-2650-448a-ad99-abf69391c590" />
<img width="1158" height="1460" alt="IMG_5053" src="https://github.com/user-attachments/assets/0c424689-7e74-4389-be78-d0865b849c4a" />

After it run the result will automatically come out in our Dbeaver then we just need to write another code to let the result come out
<img width="1600" height="846" alt="IMG_5052" src="https://github.com/user-attachments/assets/17f37f2e-55a1-4204-9a39-dcc8816b29ca" />
<img width="1600" height="850" alt="IMG_5051" src="https://github.com/user-attachments/assets/a4bc8a28-b948-4d5d-86d5-beff34f1ce39" />
<img width="1600" height="900" alt="IMG_5050" src="https://github.com/user-attachments/assets/8d291943-1318-4e14-bb80-8d8c6ff59ff8" />




