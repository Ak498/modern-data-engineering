with source as (

    select *
    from {{ ref('raw_repayment_events') }}

)

select
    cast(repayment_id as varchar) as repayment_id,
    cast(loan_id as varchar) as loan_id,
    cast(payment_date as date) as payment_date,
    cast(repayment_amount as decimal(18, 2)) as repayment_amount,
    cast(updated_at as timestamp) as updated_at,
    cast(ingested_at as timestamp) as ingested_at
from source
