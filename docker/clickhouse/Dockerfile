FROM clickhouse/clickhouse-server:24.8

COPY docker/clickhouse/init/01_create_table.sql /docker-entrypoint-initdb.d/01_create_table.sql
COPY docker/clickhouse/init/02_load_data.sh /docker-entrypoint-initdb.d/02_load_data.sh

RUN chmod +x /docker-entrypoint-initdb.d/02_load_data.sh
