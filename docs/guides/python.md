# Python

For what SQL cannot say well. There are two ways; start with the first.

| | Use it when |
|---|---|
| **A function**, called in SQL | One value needs some logic: clean a text, find a district, give a score |
| **A whole job in Python** | The query itself is easier to write in Python than in SQL |

## A function

**Functions → New function.** Write a normal Python function, and say above it which type comes out:

```python
from pyflink.table.udf import udf


@udf(result_type="STRING")
def size_of(amount):
    if amount is None:
        return None
    return "large" if amount > 100 else "small"
```

Under **Try it**, write one call on each line, such as `130` or `"Hanoi", 3`, and press **Run**. You see what comes out, what `print` wrote, and the line of a mistake. Then **Save function**.

![A function with three calls that were tried](../images/function-light.png)

Now everybody can call it in the SQL of a [streaming job](streaming-jobs.md) or a task of a [batch job](batch-jobs.md):

```sql
SELECT size_of(amount) AS size, COUNT(*) AS orders FROM orders GROUP BY size_of(amount)
```

- A value can be missing: then it is `None`.
- `DECIMAL` comes in as Python's `Decimal`, and a time as `datetime`.
- `result_type` is a type of Flink SQL: `STRING`, `INT`, `BIGINT`, `DOUBLE`, `DECIMAL(10, 2)`, `TIMESTAMP(3)`, `BOOLEAN`.
- `@udtf` makes many rows from one, and `@udaf` one from many: see [Flink's pages](https://nightlies.apache.org/flink/flink-docs-release-2.2/docs/dev/python/table/udfs/overview/).
- Worksheets cannot call functions. To see results, make a job and read its table in a worksheet.

### Change a function

Saving makes a new version. **Jobs that run do not change**: each keeps the version that it was saved with. To use the new one, open the job, press **Edit**, save, and deploy that version. If it goes wrong, the job goes back by itself, function included.

A function that a job calls, in any of its versions, cannot be deleted.

## A whole job

**Streaming jobs → New job**, and choose **Python**. Write a function `job` that returns one table:

```python
def job(t_env):
    orders = t_env.sql_query("SELECT city, amount FROM orders WHERE amount > 20")
    return orders.distinct()
```

- All saved tables are there: `t_env.from_path("orders")`, or `t_env.sql_query(...)`. Write the name of a table as it is in quotes, so that the platform finds it.
- Your saved functions work in `sql_query` too.
- The platform writes the rows to the table that you choose in the form. Do not write `execute_insert` or `execute_sql`.

Everything else is as with SQL: versions, reviews, **Deploy**, going back, charts.

## Libraries

numpy, pandas and pyarrow are there, and all of Python 3.12. Others: ask the data team. A function cannot import another saved function.

## For the data team

- Jobs with Python run on the cluster **python** (Flink's page: port 8085), so they cannot slow down SQL jobs. Why, and how: [decision 0007](../adr/0007-python-on-its-own-cluster.md).
- **This is code of your users on your machines.** It can read what its container can, such as the key of the storage. Keep [reviews](teams.md#reviews) on: they show the code of the functions too. **Try it** runs before any review, in the runner.
- Add a library in `infrastructure/flink/requirements.txt` (the way is at the top of the file), then build the image and start the machines again.
- Settings: `SLOTS_PYTHON`, `PYTHON_TASKMANAGER_LIMIT`, `RUNNER_MEMORY`. A function needs about 250 MB for each slot, outside of Flink's own memory.
