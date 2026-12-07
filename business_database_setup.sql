CREATE TABLE customers (
    customer_id SERIAL PRIMARY KEY,
    customer_name VARCHAR(100) NOT NULL,
    email VARCHAR(100) UNIQUE,
    phone VARCHAR(15),
    city VARCHAR(50),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE products (
    product_id SERIAL PRIMARY KEY,
    product_name VARCHAR(100) NOT NULL,
    category VARCHAR(50),
    price DECIMAL(10,2) NOT NULL,
    stock_quantity INT DEFAULT 0,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE orders (
    order_id SERIAL PRIMARY KEY,
    customer_id INT REFERENCES customers(customer_id),
    order_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    order_status VARCHAR(30),
    total_amount DECIMAL(10,2) NOT NULL
);

CREATE TABLE order_items (
    order_item_id SERIAL PRIMARY KEY,
    order_id INT REFERENCES orders(order_id),
    product_id INT REFERENCES products(product_id),
    quantity INT NOT NULL,
    unit_price DECIMAL(10,2) NOT NULL
);

INSERT INTO customers (customer_name, email, phone, city)
VALUES
('Aarav Sharma', 'aarav@gmail.com', '9876543210', 'Pune'),
('Priya Patel', 'priya@gmail.com', '9876543211', 'Mumbai'),
('Rahul Verma', 'rahul@gmail.com', '9876543212', 'Delhi'),
('Sneha Joshi', 'sneha@gmail.com', '9876543213', 'Pune'),
('Aditya Mehta', 'aditya@gmail.com', '9876543214', 'Bangalore'),
('Neha Desai', 'neha@gmail.com', '9876543215', 'Mumbai'),
('Rohan Kulkarni', 'rohan@gmail.com', '9876543216', 'Hyderabad'),
('Ananya Singh', 'ananya@gmail.com', '9876543217', 'Delhi'),
('Karan Shah', 'karan@gmail.com', '9876543218', 'Pune'),
('Isha Kapoor', 'isha@gmail.com', '9876543219', 'Bangalore');

SELECT * FROM customers;

INSERT INTO products (product_name, category, price, stock_quantity)
VALUES
('Laptop', 'Electronics', 55000, 20),
('Smartphone', 'Electronics', 25000, 35),
('Headphones', 'Electronics', 2000, 50),
('Office Chair', 'Furniture', 7500, 15),
('Study Table', 'Furniture', 12000, 10),
('Running Shoes', 'Fashion', 3000, 40),
('T-Shirt', 'Fashion', 800, 60),
('Washing Machine', 'Appliances', 28000, 12),
('Refrigerator', 'Appliances', 35000, 8),
('Water Bottle', 'Accessories', 500, 100);

SELECT * FROM products;

INSERT INTO orders (customer_id, order_date, order_status, total_amount)
VALUES
(1, '2026-11-01 10:30:00', 'Completed', 57000),
(2, '2026-11-03 14:15:00', 'Completed', 25000),
(3, '2026-11-05 11:00:00', 'Pending', 9500),
(4, '2026-11-08 16:20:00', 'Completed', 12800),
(5, '2026-11-10 12:45:00', 'Completed', 35000),
(6, '2026-11-12 09:30:00', 'Cancelled', 3000),
(7, '2026-11-15 18:00:00', 'Completed', 55000),
(8, '2026-11-18 13:10:00', 'Pending', 7500),
(9, '2026-11-20 15:30:00', 'Completed', 28000),
(10, '2026-11-22 17:45:00', 'Completed', 4000);

INSERT INTO order_items (order_id, product_id, quantity, unit_price)
VALUES
(1, 1, 1, 55000),
(1, 3, 1, 2000),
(2, 2, 1, 25000),
(3, 4, 1, 7500),
(3, 10, 4, 500),
(4, 5, 1, 12000),
(4, 7, 1, 800),
(5, 9, 1, 35000),
(6, 6, 1, 3000),
(7, 1, 1, 55000),
(8, 4, 1, 7500),
(9, 8, 1, 28000),
(10, 3, 2, 2000);

SELECT
    orders.order_id,
    customers.customer_name,
    orders.total_amount
FROM orders
JOIN customers
ON orders.customer_id = customers.customer_id;

SELECT
    products.product_name,
    order_items.quantity
FROM order_items
JOIN products
ON order_items.product_id = products.product_id;

SELECT SUM(total_amount)
FROM orders
WHERE order_status = 'Completed';

SELECT MAX(total_amount)
FROM orders;

SELECT MIN(total_amount)
FROM orders;

SELECT COUNT(*)
FROM customers;

SELECT order_status, SUM(total_amount)
FROM orders
GROUP BY order_status;

SELECT customer_id, COUNT(*)
FROM orders
GROUP BY customer_id;

SELECT product_name, price
FROM products
ORDER BY price DESC
LIMIT 5;