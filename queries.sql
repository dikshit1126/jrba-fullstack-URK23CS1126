-- Q1
SELECT id, name, sport, price_per_hour
FROM courts
WHERE is_active = 1
ORDER BY price_per_hour DESC, id;

-- Q2
SELECT b.id, c.name AS court_name, u.name AS customer_name,
       b.start_hour, b.hours
FROM bookings AS b
JOIN courts AS c ON c.id = b.court_id
JOIN users AS u ON u.id = b.user_id
WHERE b.status = 'booked' AND b.play_date = '2026-12-12'
ORDER BY b.court_id, b.start_hour;

-- Q3
SELECT c.name,
       COUNT(b.id) AS bookings,
       COALESCE(SUM(b.amount), 0) AS revenue
FROM courts AS c
LEFT JOIN bookings AS b
  ON b.court_id = c.id AND b.status = 'booked'
WHERE c.is_active = 1
GROUP BY c.id, c.name
ORDER BY revenue DESC, c.id;

-- Q4
SELECT u.name,
       COUNT(b.id) AS bookings,
       SUM(b.amount) AS total_spent
FROM users AS u
JOIN bookings AS b ON b.user_id = u.id
WHERE u.role = 'customer' AND b.status = 'booked'
GROUP BY u.id, u.name
ORDER BY total_spent DESC, u.id;

-- Q5
SELECT id, start_hour, hours
FROM bookings
WHERE status = 'booked'
  AND court_id = 1
  AND play_date = '2026-12-12'
  AND start_hour < 21
  AND start_hour + hours > 19
ORDER BY start_hour;
