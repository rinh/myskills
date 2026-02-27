---
name: blf-payorder-retry
description: Generate batch retry scripts for payment orders using blfmcp tools. Use when user needs to retry failed/init payment orders (131/132 orders) by providing either original payment request codes (with letters like FK20260104213) or 131 order numbers (like 1310203913309878).
---

# BLF PayOrder Retry

Generate batch retry scripts for payment orders with automatic filtering and retry logic.

## Prerequisites

**REQUIRED**: `blfmcp` MCP tools must be available. If not available, refuse to proceed with the task.

Required tools from `blfmcp`:
- `fetch_data_from_db` - Query database
- `get_order_store_data` - Query OrderStore for order status

## Workflow

### Step 1: Detect Input Type
- Original payment request codes (e.g., `FK20260104213`, `CQ20260201364`) - contains letters
- 131 order numbers (e.g., `1310203913309878`) - starts with 131

### Step 2: Get 131 Order Numbers

**If input is original request codes**:
- Use `fetch_data_from_db` tool:
  - **db_name**: `finance_buffett_pay`
  - **sql**: `SELECT payment_req_code, pay_center_pay_code FROM payment_order WHERE payment_req_code IN ('CODE1', 'CODE2', ...)`

**If input is already 131 orders**:
- Use directly, skip this step

### Step 3: Query OrderStore Status

For each 131 order number, use `get_order_store_data` tool:
- **order_num**: The 131 order number (e.g., `1310203913309878`)

From the result, extract:
- `trade_pay_order_status` = `orderStatus` field
- `pay_order_status` = `payOrderBeans[0].orderStatus` (if payOrderBeans exists and not empty)

### Step 4: Filter Orders

Keep only orders where:
- `trade_pay_order_status` == `"init"` AND
- `pay_order_status` == `"save"`

### Step 5: Generate Bash Script

Create bash script at `/tmp/retry_orders.sh` with:

```bash
#!/bin/bash

orders=(
    "1310203..."
    ...
)

failed_orders=()
url="http://127.0.0.1:8080/remit/door/fail/retry/v1"

echo "Starting retry for ${#orders[@]} orders..."

for order_no in "${orders[@]}"; do
    echo "Processing: $order_no"
    
    retry_count=0
    max_retry=3
    success=false
    
    while [ $retry_count -lt $max_retry ] && [ "$success" = false ]; do
        response=$(curl -s -X POST --data "orderNo=${order_no}&ignoreStatus=0" "$url")
        
        if echo "$response" | grep -q '"returnCode":"success"'; then
            echo "${order_no}OK"
            success=true
        else
            retry_count=$((retry_count + 1))
            [ $retry_count -lt $max_retry ] && sleep 1
        fi
    done
    
    [ "$success" = false ] && failed_orders+=("$order_no")
    sleep 1
done

echo ""
echo "Failed orders:"
printf '%s\n' "${failed_orders[@]}"
```

Make the script executable: `chmod +x /tmp/retry_orders.sh`

## Output Summary

Report to user:
- Total orders processed
- Orders needing retry (init/save)
- Other status distribution
- Path to generated script
- Command to run: `bash /tmp/retry_orders.sh`
