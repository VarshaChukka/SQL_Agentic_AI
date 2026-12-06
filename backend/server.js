import express from "express";
import cors from "cors";
import pkg from "pg";

const { Pool } = pkg;

const app = express();
app.use(cors());
app.use(express.json());

// PostgreSQL connection
const pool = new Pool({
  user: "postgres",
  host: "localhost",
  database: "your_db",
  password: "your_password",
  port: 5432,
});

// API to run SQL
app.post("/query", async (req, res) => {
  try {
    const { query } = req.body;

    const result = await pool.query(query);

    res.json({
      columns: result.fields.map(f => f.name),
      rows: result.rows.map(row => Object.values(row)),
      totalRows: result.rowCount,
      executionTime: "real-time", // you can measure later
    });
  } catch (err) {
    res.status(500).json({ error: err.message });
  }
});

app.listen(5000, () => console.log("Server running on port 5000"));