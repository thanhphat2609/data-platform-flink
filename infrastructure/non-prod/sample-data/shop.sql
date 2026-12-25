-- The database "shop": the customers of the sample orders, and an empty table for daily results.
CREATE TABLE customers (
  customer_id BIGINT PRIMARY KEY,
  name VARCHAR(100) NOT NULL,
  tier VARCHAR(20) NOT NULL,
  since DATE NOT NULL
);

INSERT INTO customers
WITH RECURSIVE numbers (n) AS (SELECT 0 UNION ALL SELECT n + 1 FROM numbers WHERE n < 499)
SELECT n, CONCAT('Customer ', n), ELT(1 + n % 3, 'gold', 'silver', 'basic'), DATE_ADD('2024-01-01', INTERVAL n DAY)
FROM numbers;

CREATE TABLE tier_daily (
  `day` DATE NOT NULL,
  tier VARCHAR(20) NOT NULL,
  orders BIGINT NOT NULL,
  revenue DECIMAL(18, 2),
  PRIMARY KEY (`day`, tier)
);

-- So that streaming jobs can follow the changes of its tables.
GRANT REPLICATION SLAVE, REPLICATION CLIENT ON *.* TO 'platform'@'%';
