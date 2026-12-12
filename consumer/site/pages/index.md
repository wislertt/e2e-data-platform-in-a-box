---
title: Hello
---

```sql hello
select
    count(*) as row_count,
    strftime(max(_business_date), '%Y-%m-%d') as last_business_day
from pay.exp__hello
```

Rows: <Value data={hello} column=row_count/>

Last business day: <Value data={hello} column=last_business_day/>
