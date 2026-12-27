from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from inventory.models import (
    OutletRequestItem,
    Stock,
    StockMovement,
    StockTransfer,
)


@transaction.atomic
def dispatch_stock_transfer(transfer_id, user):
    """
    BUSINESS FLOW:
    When Admin clicks Dispatch:

    1. Fetch the StockTransfer and lock it to prevent simultaneous dispatch.
    2. Check that the transfer is in DRAFT status.
    3. For every transfer item:
       - Deduct dispatched quantity from source outlet's available stock.
       - Add the same quantity to destination outlet's in-transit stock.
       - Create a TRANSFER_OUT movement record.
       - Update the related OutletRequestItem, if a request exists.
    4. Change transfer status to IN_TRANSIT.

    Example:
    Warehouse (Outlet 1): quantity = 50
    Retail Outlet (Outlet 2): no Stock row exists

    Dispatch 10 units:

    Warehouse:
        quantity = 50 - 10 = 40

    Retail Outlet:
        get_or_create() creates a Stock row with all quantities initially 0.
        in_transit_quantity = 0 + 10 = 10

    The 10 units are not sellable yet. They are travelling to the outlet.
    """

    # Fetch the transfer using its ID and lock the database row.
    # select_for_update() prevents another transaction from modifying
    # this transfer simultaneously.
    transfer = StockTransfer.objects.select_for_update().get(pk=transfer_id)

    # Only a DRAFT transfer can be dispatched.
    # This prevents dispatching the same transfer multiple times.
    if transfer.status != 'DRAFT':
        raise ValidationError(
            f"Only DRAFT transfers can be dispatched. Current status: '{transfer.status}'."
        )

    # Fetch all products included in this transfer.
    # select_related('product') fetches related Product data using JOIN.
    # select_for_update() locks the transfer-item rows.
    items = list(transfer.items.select_related('product').select_for_update())

    # A transfer without any products cannot be dispatched.
    if not items:
        raise ValidationError("Cannot dispatch a transfer with no items.")

    # Process every product included in the transfer.
    for item in items:

        # dispatched_qty comes from StockTransferItem.
        # Every product must have a positive dispatch quantity.
        if item.dispatched_qty <= 0:
            raise ValidationError(
                f"Dispatched quantity must be greater than zero for {item.product.sku}."
            )

        # Find the source outlet's Stock row for this product.
        # If no row exists, Django creates one with quantity = 0.
        # select_for_update() locks an existing row during this transaction.
        source_stock = Stock.objects.select_for_update().filter(
            product=item.product,
            outlet=transfer.source_outlet,
        ).first()

        # Check whether the warehouse/source outlet has enough sellable stock.
        # Damaged and in-transit quantities are not included in quantity.
        if not source_stock or source_stock.quantity < item.dispatched_qty:
            available = source_stock.quantity if source_stock else 0
            raise ValidationError(
                f"Insufficient stock for {item.product.sku} at {transfer.source_outlet.name}. "
                f"Available: {available}, Required: {item.dispatched_qty}."
            )

        # Find the destination outlet's Stock row for this product.
        # If this product has never been stocked at the destination,
        # Django creates a new row with all quantity fields initialized to 0.
        #
        # Example:
        # outlet_id = 2, product_id = X
        # quantity = 0
        # in_transit_quantity = 0
        # damaged_quantity = 0
        dest_stock, _ = Stock.objects.select_for_update().get_or_create(
            product=item.product,
            outlet=transfer.destination_outlet,
        )

        # Move stock out of the source outlet's sellable inventory.
        #
        # Example:
        # Warehouse quantity = 50
        # dispatched_qty = 10
        # New warehouse quantity = 40
        source_stock.quantity -= item.dispatched_qty
        source_stock.save(update_fields=['quantity', 'updated_at'])

        # Add dispatched stock to the destination outlet's in-transit bucket.
        #
        # Example:
        # Destination in_transit_quantity = 0
        # dispatched_qty = 10
        # New in_transit_quantity = 10
        #
        # This stock is not yet available for billing.
        dest_stock.in_transit_quantity += item.dispatched_qty
        dest_stock.save(update_fields=['in_transit_quantity', 'updated_at'])

        # Create an audit record for the dispatch operation.
        # This records which product moved, how much moved, and between which outlets.
        # It does not update Stock quantities; those were updated above.
        StockMovement.objects.create(
            product=item.product,
            movement_type='TRANSFER_OUT',
            source_outlet=transfer.source_outlet,
            destination_outlet=transfer.destination_outlet,
            quantity=item.dispatched_qty,
            unit_cost=item.unit_cost,
            reference_type='StockTransfer',
            reference_id=transfer.id,
            batch_code=item.batch_code,
            created_by=user,
        )

        # If this transfer was created against an OutletRequest,
        # update the corresponding requested product's dispatched quantity.
        if transfer.outlet_request_id:

            # Find the request item belonging to this request and product.
            # Lock the row before updating it.
            req_item = OutletRequestItem.objects.select_for_update().filter(
                outlet_request_id=transfer.outlet_request_id,
                product=item.product,
            ).first()

            # Update the request only if the matching product exists.
            #
            # Example:
            # Previously dispatched = 5
            # Current dispatch = 10
            # New dispatched_qty = 15
            if req_item:
                req_item.dispatched_qty += item.dispatched_qty
                req_item.save(update_fields=['dispatched_qty'])

    # All products have been dispatched successfully.
    # Change the transfer status so the destination outlet can verify it.
    transfer.status = 'IN_TRANSIT'

    # Record which user performed the dispatch and when it happened.
    transfer.dispatched_by = user
    transfer.dispatched_at = timezone.now()

    transfer.save(update_fields=['status', 'dispatched_by', 'dispatched_at', 'updated_at'])

    # If this transfer belongs to an OutletRequest,
    # update the request's status to DISPATCHED.
    if transfer.outlet_request:
        transfer.outlet_request.status = 'DISPATCHED'
        transfer.outlet_request.save(update_fields=['status', 'updated_at'])

    return transfer


@transaction.atomic
def verify_stock_transfer(transfer_id, received_items, user):
    """
    BUSINESS FLOW:
    When the truck arrives and the Manager clicks Verify:

    1. Fetch and lock the StockTransfer.
    2. Allow verification only for IN_TRANSIT or PARTIALLY_RECEIVED transfers.
    3. For every submitted transfer item:
       - Calculate accepted and damaged quantities.
       - Check that the total does not exceed the dispatched quantity.
       - Reduce destination in-transit quantity.
       - Add accepted quantity to destination sellable stock.
       - Add damaged quantity to destination damaged stock.
       - Create TRANSFER_IN and DAMAGE movement records as applicable.
       - Update received_qty and damaged_qty in StockTransferItem.
    4. Mark the transfer COMPLETED when every item is fully accounted for.
       Otherwise, keep it PARTIALLY_RECEIVED.

    Example:
    Destination before verification:
        quantity = 0
        in_transit_quantity = 10
        damaged_quantity = 0

    Manager verifies:
        accepted_qty = 8
        damaged_qty = 2

    Destination after verification:
        quantity = 8
        in_transit_quantity = 0
        damaged_quantity = 2

    Only the 8 accepted units become sellable.
    The 2 damaged units remain separately tracked.
    """

    # Fetch the transfer using its ID and lock it.
    # This prevents two users from verifying the same transfer simultaneously.
    transfer = StockTransfer.objects.select_for_update().get(pk=transfer_id)

    # Verification is allowed only after dispatch.
    # PARTIALLY_RECEIVED allows the Manager to verify remaining quantities later.
    if transfer.status not in ('IN_TRANSIT', 'PARTIALLY_RECEIVED'):
        raise ValidationError(
            f"Cannot verify transfer in '{transfer.status}' status."
        )

    # Create a dictionary using StockTransferItem IDs as keys.
    #
    # Example:
    # {
    #     1: StockTransferItem object,
    #     2: StockTransferItem object
    # }
    #
    # This allows us to find the correct transfer item using item_id
    # received from the frontend.
    items_by_id = {
        item.id: item
        for item in transfer.items.select_related('product').select_for_update()
    }

    # Process the quantities submitted by the Manager.
    for entry in received_items:

        # Find the StockTransferItem using its ID.
        # item_id is the StockTransferItem ID, not the Product ID.
        # The returned object gives access to product, dispatched_qty,
        # received_qty, damaged_qty, unit_cost, and batch_code.
        item = items_by_id.get(entry['item_id'])

        # Reject an item ID that does not belong to this transfer.
        if not item:
            raise ValidationError(f"Transfer item {entry['item_id']} not found.")

        # Get the quantities entered by the Manager.
        # If a quantity is not provided, its default value is 0.
        accepted_qty = int(entry.get('accepted_qty', 0))
        damaged_qty = int(entry.get('damaged_qty', 0))

        # Calculate the total quantity verified in this submission.
        total_now = accepted_qty + damaged_qty

        # Negative quantities are not allowed.
        if accepted_qty < 0 or damaged_qty < 0:
            raise ValidationError("Quantities cannot be negative.")

        # Skip this item if the Manager has not verified any quantity.
        if total_now == 0:
            continue

        # Calculate how much was already verified in previous submissions.
        #
        # Example:
        # dispatched_qty = 10
        # received_qty = 5
        # damaged_qty = 1
        # already_processed = 6
        already_processed = item.received_qty + item.damaged_qty

        # Previously verified + currently verified quantity
        # must never exceed the dispatched quantity.
        #
        # Example:
        # Already processed = 6
        # Current accepted + damaged = 5
        # Total = 11
        # Dispatched = 10
        # Reject because 11 > 10.
        if already_processed + total_now > item.dispatched_qty:
            raise ValidationError(
                f"Verified quantity exceeds dispatched quantity for {item.product.sku}."
            )

        # Find the destination outlet's Stock row for this product.
        # Normally this row was created during dispatch.
        # If it does not exist, get_or_create() creates it with zero quantities.
        dest_stock, _ = Stock.objects.select_for_update().get_or_create(
            product=item.product,
            outlet=transfer.destination_outlet,
        )

        # Check that enough quantity is still marked as in transit.
        # This prevents verifying more stock than the destination currently
        # records as travelling.
        if dest_stock.in_transit_quantity < total_now:
            raise ValidationError(
                f"In-transit quantity mismatch for {item.product.sku} at {transfer.destination_outlet.name}."
            )

        # Remove the verified quantity from the in-transit bucket.
        #
        # Example:
        # in_transit_quantity = 10
        # accepted_qty = 8
        # damaged_qty = 2
        # total_now = 10
        # New in_transit_quantity = 0
        dest_stock.in_transit_quantity -= total_now

        # Process accepted/good-quality stock.
        if accepted_qty > 0:

            # Add accepted units to the destination outlet's sellable stock.
            #
            # Example:
            # Existing quantity = 20
            # accepted_qty = 8
            # New quantity = 28
            dest_stock.quantity += accepted_qty

            # Record the accepted quantity in the stock movement history.
            # This is an audit record of stock entering the destination outlet.
            StockMovement.objects.create(
                product=item.product,
                movement_type='TRANSFER_IN',
                source_outlet=transfer.source_outlet,
                destination_outlet=transfer.destination_outlet,
                quantity=accepted_qty,
                unit_cost=item.unit_cost,
                reference_type='StockTransfer',
                reference_id=transfer.id,
                batch_code=item.batch_code,
                created_by=user,
            )

        # Process damaged stock separately.
        if damaged_qty > 0:

            # Add damaged units to the destination outlet's damaged stock.
            # These units do not increase sellable quantity.
            #
            # Example:
            # Existing damaged_quantity = 0
            # damaged_qty = 2
            # New damaged_quantity = 2
            dest_stock.damaged_quantity += damaged_qty

            # Create a separate DAMAGE movement record.
            # This provides an audit trail for products damaged during transfer.
            StockMovement.objects.create(
                product=item.product,
                movement_type='DAMAGE',
                source_outlet=transfer.source_outlet,
                destination_outlet=transfer.destination_outlet,
                quantity=damaged_qty,
                unit_cost=item.unit_cost,
                reference_type='StockTransfer',
                reference_id=transfer.id,
                batch_code=item.batch_code,
                reason='Damaged during outlet transfer',
                created_by=user,
            )

        # Save all three quantity changes in the destination Stock row.
        #
        # quantity             = sellable stock
        # in_transit_quantity  = stock still travelling
        # damaged_quantity     = damaged/non-sellable stock
        dest_stock.save(
            update_fields=['quantity', 'in_transit_quantity', 'damaged_quantity', 'updated_at']
        )

        # Update the transfer item with the quantities verified in this submission.
        #
        # Example:
        # Previous received_qty = 5
        # Current accepted_qty = 8
        # New received_qty = 13
        #
        # Damaged quantity is tracked separately in damaged_qty.
        item.received_qty += accepted_qty
        item.damaged_qty += damaged_qty
        item.save(update_fields=['received_qty', 'damaged_qty'])

    # Check whether every product in the transfer has been fully accounted for.
    #
    # For each item:
    # received_qty + damaged_qty must cover dispatched_qty.
    #
    # If even one product has remaining unverified quantity,
    # all_done becomes False.
    all_done = all(
        (i.received_qty + i.damaged_qty) >= i.dispatched_qty
        for i in items_by_id.values()
    )

    # If every item is accounted for, the transfer is COMPLETED.
    # Otherwise, it remains PARTIALLY_RECEIVED for further verification.
    transfer.status = 'COMPLETED' if all_done else 'PARTIALLY_RECEIVED'

    # Record who verified the transfer and when.
    transfer.received_by = user
    transfer.received_at = timezone.now()

    transfer.save(update_fields=['status', 'received_by', 'received_at', 'updated_at'])

    # Mark the associated OutletRequest as COMPLETED
    # only when the entire stock transfer has been accounted for.
    if all_done and transfer.outlet_request:
        transfer.outlet_request.status = 'COMPLETED'
        transfer.outlet_request.save(update_fields=['status', 'updated_at'])

    return transfer