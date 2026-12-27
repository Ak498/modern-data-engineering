with current_rows as (

    select
        repayment_id,
        count(*) as current_count
    from {{ ref('snap_repayments') }}
    where dbt_valid_to is null
    group by repayment_id

)

select
    repayment_id,
    coalesce(s.current_count, 0) as current_count

from {{ ref('fct_repayments_incremental') }} f

full outer join current_rows s
    using (repayment_id)

where f.repayment_id is null
   or coalesce(s.current_count, 0) <> 1
