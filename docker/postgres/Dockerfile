FROM postgres:16

COPY docker/postgres/init/01_create_table.sql /docker-entrypoint-initdb.d/01_create_table.sql
COPY docker/postgres/init/02_load_data.sh /docker-entrypoint-initdb.d/02_load_data.sh

RUN chmod +x /docker-entrypoint-initdb.d/02_load_data.sh
