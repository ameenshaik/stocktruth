# Pinned versions

Last reviewed: 2026-12-31.

## Rules

1. **Compatibility first.** A version is chosen from the other tools' tested matrices, never because it is newest.
2. **At least 14 days old.** New releases can carry regressions or, rarely, malicious code; we let them settle.
3. **linux/arm64 required.** Development runs on Apple Silicon; every image must publish an arm64 build.
4. **Exact tags only.** Never `latest` or a bare major version in Compose files or build files.
5. **Pin just in time.** A tool is pinned when it enters the project, by these same rules, so pins are never stale.
6. **Upgrades need an ADR.** Changing a pinned version means a decision record explaining why.

## Pinned now (weeks 2 to 5)

| Component | Version | Image or artifact | Why this version | arm64 |
| --- | --- | --- | --- | --- |
| Apache Kafka (KRaft) | 4.3.1 | `apache/kafka:4.3.1` | Debezium 3.7.1 is built against Kafka Connect 4.3.1 and tested with 4.3.1 brokers | ✅ |
| Debezium + Kafka Connect | 3.7.1.Final | `quay.io/debezium/connect:3.7.1.Final` | Latest stable series (released 2026-11-06); bundles Kafka Connect 4.3.1 | ✅ |
| Schema Registry | Confluent Platform 8.3.1 | `confluentinc/cp-schema-registry:8.3.1` | CP 8.3 is the line built on Kafka 4.3; 8.4 moves to Kafka 4.4 | ✅ |
| Avro converter for Connect | 8.3.1 | `io.confluent:kafka-connect-avro-converter:8.3.1` | Matches the Schema Registry version; added to the Connect image | n/a (jar) |
| PostgreSQL | 18 | `postgres:18` (exact minor recorded at first pull) | Supported by Debezium since 3.4; a year of maturity | ✅ |
| Apache Flink | 2.3.1 | `flink:2.3.1-java17` | Iceberg 1.12 supports Flink up to 2.3; 2.4.0 (2026-12-22) is not yet supported | ✅ |
| Flink Kafka connector | 5.0.0-2.2 | `org.apache.flink:flink-connector-kafka:5.0.0-2.2` | Kafka 4.x client; connector API is stable across Flink 2.x minors. Verify on Flink 2.3.1 in week 4; fall back to 4.0.1-2.0 if it fails | n/a (jar) |
| Flink Avro (Confluent) format | 2.3.1 | `org.apache.flink:flink-avro-confluent-registry:2.3.1` | Ships with Flink; reads Schema Registry Avro | n/a (jar) |
| Apache Iceberg | 1.12.0, format v2 | `iceberg-flink-runtime-2.3`, Kafka Connect runtime 1.12.0 | Supports Flink 1.20, 2.1, 2.2, 2.3 and Spark 3.5, 4.0, 4.1 | n/a (jar) |
| Iceberg REST catalog | Lakekeeper v0.15.0 | `quay.io/lakekeeper/catalog:v0.15.0` | Released 2026-11-06; stores metadata in our Postgres (own database), so no extra service | ✅ |
| Object storage | SeaweedFS 4.56 | `chrislusf/seaweedfs:4.56` | S3-compatible, single process for local use; MinIO repository archived April 2026 | ✅ |
| Java | Temurin 17.0.21.1 | local JDK; `-java17` images | Supported by every JVM tool above; includes the Java4Shell fix | n/a |
| Python | 3.13 | `.python-version` | Broad library support; 3.14 newer than some adapters need | n/a |

## Pin when introduced

| Component | Planned | Introduced in |
| --- | --- | --- |
| Flink JDBC connector (Postgres module) | 4.x line for Flink 2.x | Week 6 (serving sink) |
| Spark | 4.1.x | Week 9 (compaction, rebuilds) |
| Trino and dbt Core with dbt-trino | Current stable at introduction | Week 8 |
| Apache Airflow | 3.x | Week 8 |
| Prometheus, Grafana, Alertmanager | Current stable at introduction | Week 9 |
| Terraform and AWS provider | Current stable at introduction | V3 |

## Sources

- [Debezium releases and tested versions](https://debezium.io/releases/)
- [Debezium 3.7 release notes](https://debezium.io/releases/3.7/release-notes)
- [Apache Kafka 4.3.1 release announcement](https://kafka.apache.org/blog/2026/06/25/apache-kafka-4.3.1-release-announcement/)
- [Confluent Platform 8.3 release notes](https://docs.confluent.io/platform/8.3/release-notes/index.html)
- [Apache Flink 2.3.1 release announcement](https://flink.apache.org/2026/12/05/apache-flink-2.3.1-release-announcement/)
- [Flink Kafka connector 5.0.0-2.2 on Maven Central](https://central.sonatype.com/artifact/org.apache.flink/flink-connector-kafka/5.0.0-2.2)
- [Apache Iceberg 1.12.0 release](https://iceberg.apache.org/blog/apache-iceberg-1.12.0-release/)
- [Lakekeeper release notes](https://docs.lakekeeper.io/about/release-notes/)
- [SeaweedFS 4.56 release](https://github.com/seaweedfs/seaweedfs/releases/tag/4.56)
