-- Read-only examples accepted by the SQL guard
SELECT customer_state, COUNT(*) AS orders FROM customers GROUP BY 1 ORDER BY 2 DESC;
WITH late AS (SELECT order_id, order_delivered_customer_date > order_estimated_delivery_date AS is_late FROM orders)
SELECT AVG(is_late) AS late_rate FROM late;
SELECT category, SUM(units) AS units FROM daily_category_units GROUP BY 1 ORDER BY 2 DESC;
