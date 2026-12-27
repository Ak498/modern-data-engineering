with expected as (

    select
        repayment_id,
        loan_id,
        payment_date,
        repayment_amount,
        updated_at
    from {{ ref('stg_repayment_events') }}

    qualify row_number() over (
        partition by repayment_id
        order by updated_at desc, ingested_at desc
    ) = 1

),

actual as (

    select
        repayment_id,
        loan_id,
        payment_date,
        repayment_amount,
        updated_at
    from {{ ref('fct_repayments_incremental') }}

)

(
    select * from expected
    except all
    select * from actual
)

union all

(
    select * from actual
    except all
    select * from expected
)
