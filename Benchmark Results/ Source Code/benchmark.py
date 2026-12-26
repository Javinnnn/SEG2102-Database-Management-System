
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
