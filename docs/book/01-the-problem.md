# 1. The problem

A food delivery company gets new orders every second. Somewhere in the company, three people have a question.

- An **analyst** asks: how much did each city sell in the last hour?
- A **fraud team** asks: which customer made ten orders in five minutes?
- A **manager** wants one table each morning, with yesterday's sales.

The data for all three is already there. Each order is a message in Kafka, and each customer is a row in MySQL. Still, all three will probably wait for days. Why?

## The long way

In many companies, the way from a question to an answer looks like this:

1. Ask who owns the data, and what the fields mean.
2. Ask the data team for a pipeline.
3. Wait, because ten other teams asked too.
4. Get the pipeline, and see that the question was a little different.
5. Go back to step 2.

Nobody does anything wrong here. The data team is simply the only door, and everybody has to go through it.

## The other extreme

The opposite is also bad. Give every team its own servers and full freedom, and you soon have fifty pipelines in fifty styles. Some have no owner any more. Some lose data when they are restarted, and nobody notices for a month.

## A platform is the middle way

A **self-service platform** gives people a safe way to do the work themselves. The data team stops building every pipeline. It builds the place where pipelines are made.

A good one keeps two promises:

- **To its users:** you need to know your data and some SQL. You do not need to know servers.
- **To the data team:** whatever users do, they cannot break each other's work, and you can see who did what.

The second promise is the hard one. A text box for SQL can be built in a week. Making it safe takes the rest of the time.

## Four questions for the rest of the book

Each story in this book answers the same four questions in its own way:

1. How does a person **look at** live data, quickly?
2. How does a query become something that **runs all the time**?
3. How do you **change** it without losing data?
4. Who **looks after** the results, month after month?

Grab has strong answers to the first three. Netflix has a strong answer to the last one.
