CREATE NAMESPACE IF NOT EXISTS raw;
CREATE TABLE IF NOT EXISTS raw.hello (
  id INT,
  note STRING,
  business_date DATE,
  amount DECIMAL(10, 2),
  paid_at TIMESTAMP
) USING iceberg;
INSERT INTO raw.hello VALUES (1, 'hello', DATE '2026-12-11', 12.34, TIMESTAMP '2026-12-11 08:30:00');
SELECT * FROM raw.hello;
