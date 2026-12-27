{{
    config(
        materialized='incremental',
        incremental_strategy='merge',
        unique_key='repayment_id',
        merge_update_condition='DBT_INTERNAL_SOURCE.updated_at > DBT_INTERNAL_DEST.updated_at'
    )
}}

select *
from {{ ref('stg_repayment_events') }}

{% if is_incremental() %}

where ingested_at >= (
    select coalesce(
        max(ingested_at) - interval '2 days',
        timestamp '-infinity'
    )
    from {{ this }}
)

{% endif %}

qualify row_number() over (
    partition by repayment_id
    order by updated_at desc, ingested_at desc
) = 1
