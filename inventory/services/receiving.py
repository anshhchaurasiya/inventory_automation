
from django.core.exceptions import ValidationError
from django.db import transaction

from inventory.models import Stock, StockMovement, SupplierPurchase


@transaction.atomic
def receive_supplier_purchase(purchase_id, received_items, user):

    """
    received_items comes from the frontend.

    Example:
    [
        {"item_id": 1, "accepted_qty": 98, "damaged_qty": 2},
        {"item_id": 2, "accepted_qty": 50, "damaged_qty": 0},
    ]

    purchase_id identifies the SupplierPurchase record.
    item_id identifies the SupplierPurchaseItem record.
    accepted_qty represents usable goods received.
    damaged_qty represents damaged goods received.
    user represents the logged-in employee performing receiving.
    """

    # Starts a database transaction.
    # All database changes inside this function will be committed together.
    # If an error occurs, all changes will be rolled back.

    purchase = SupplierPurchase.objects.select_for_update().get(pk=purchase_id)
    # Fetches the SupplierPurchase record using the ID received from the frontend.
    # select_for_update() locks this purchase row to prevent simultaneous receiving.
    # Through this purchase object, we can access its supplier, warehouse and items.

    if purchase.status not in ('ORDERED', 'PARTIALLY_RECEIVED'):
        # Only purchases that have been ordered or partially received
        # are allowed to enter the stock receiving process.
        raise ValidationError(
            f"Cannot receive purchase in '{purchase.status}' status."
        )

    items_by_id = {
        item.id: item
        for item in purchase.items.select_related('product').select_for_update()
    }
    # purchase.items accesses all SupplierPurchaseItem records
    # associated with this particular SupplierPurchase.
    #
    # select_related('product') fetches the related Product records using JOIN.
    # It does not create products or modify the Product table.
    #
    # select_for_update() locks the selected purchase item rows.
    #
    # Creates a dictionary:
    # {
    #     purchase_item_id: SupplierPurchaseItem_object
    # }
    #
    # This allows us to retrieve a purchase item using its ID
    # without querying the database again for every frontend entry.

    for entry in received_items:
        # Iterates over each product receiving entry sent by the frontend.
        # Each entry contains item_id, accepted_qty and damaged_qty.

        item = items_by_id.get(entry['item_id'])
        # Uses the frontend's item_id to retrieve the corresponding
        # SupplierPurchaseItem object from our dictionary.
        # item is a SupplierPurchaseItem object, not a Product object.

        if not item:
            # Ensures the supplied item_id belongs to this purchase.
            raise ValidationError(f"Purchase item {entry['item_id']} not found.")

        accepted_qty = int(entry.get('accepted_qty', 0))
        # Reads accepted_qty from the frontend.
        # If the frontend does not provide it, the default value is 0.
        # Accepted quantity represents usable stock.

        damaged_qty = int(entry.get('damaged_qty', 0))
        # Reads damaged_qty from the frontend.
        # If not provided, the default value is 0.
        # Damaged quantity will be stored separately from usable stock.

        if accepted_qty < 0 or damaged_qty < 0:
            # Prevents negative quantities from being received.
            raise ValidationError("Quantities cannot be negative.")

        if accepted_qty == 0 and damaged_qty == 0:
            # If nothing was received for this purchase item,
            # skip its stock and movement updates.
            continue

        already_processed = item.received_qty + item.damaged_qty
        # Reads previously saved quantities from SupplierPurchaseItem.
        # received_qty = previously accepted goods.
        # damaged_qty = previously damaged goods.
        # Their sum represents the total quantity already processed.

        if already_processed + accepted_qty + damaged_qty > item.ordered_qty:
            # Checks whether the previous and current received quantities
            # together exceed the quantity originally ordered.
            raise ValidationError(
                f"Receiving exceeds ordered quantity for {item.product.sku}."
            )

        stock, _ = Stock.objects.select_for_update().get_or_create(
            product=item.product,
            outlet=purchase.warehouse,
        )
        # Uses item.product to identify the Product record.
        # Uses purchase.warehouse to identify the destination warehouse.
        #
        # Searches Stock for this particular product and warehouse combination.
        # If the Stock record exists, retrieves it.
        # Otherwise, creates a new Stock record with default quantities of 0.
        #
        # select_for_update() locks an existing matching Stock row.
        # stock contains the Stock object.
        # _ contains a boolean indicating whether the record was created.

        if accepted_qty > 0:
            # Executes only when usable goods have been received.

            stock.quantity += accepted_qty
            # Adds accepted goods to the warehouse's sellable stock quantity.

            StockMovement.objects.create(
                product=item.product,
                movement_type='PURCHASE_IN',
                source_outlet=None,
                destination_outlet=purchase.warehouse,
                quantity=accepted_qty,
                unit_cost=item.unit_purchase_price,
                reference_type='SupplierPurchase',
                reference_id=purchase.id,
                batch_code=item.batch_code,
                created_by=user,
            )
            # Creates a separate StockMovement record for accepted goods.
            # Records which product entered the warehouse.
            # Records the movement type as PURCHASE_IN.
            # source_outlet=None because goods came directly from the supplier.
            # destination_outlet identifies the receiving warehouse.
            # unit_cost comes from the purchase item's recorded purchase price.
            # reference_id connects this movement to its SupplierPurchase.
            # batch_code identifies the received product batch.
            # created_by identifies the employee who performed receiving.

        if damaged_qty > 0:
            # Executes only when damaged goods have been received.

            stock.damaged_quantity += damaged_qty
            # Adds damaged goods to the warehouse's damaged stock quantity.
            # These goods are kept separate from sellable stock.

            StockMovement.objects.create(
                product=item.product,
                movement_type='DAMAGE',
                source_outlet=None,
                destination_outlet=purchase.warehouse,
                quantity=damaged_qty,
                unit_cost=item.unit_purchase_price,
                reference_type='SupplierPurchase',
                reference_id=purchase.id,
                batch_code=item.batch_code,
                reason='Damaged on supplier delivery',
                created_by=user,
            )
            # Creates another StockMovement record for damaged goods.
            # This maintains a separate audit history for damaged stock.
            # The reason field explains why the goods were classified as damaged.

        stock.save(update_fields=['quantity', 'damaged_quantity', 'updated_at'])
        # Saves the updated warehouse Stock record.
        # Only the specified fields are written to the database.

        item.received_qty += accepted_qty
        # Adds the newly accepted quantity to the SupplierPurchaseItem record.
        # This keeps track of cumulative accepted goods for this purchase item.

        item.damaged_qty += damaged_qty
        # Adds the newly damaged quantity to the SupplierPurchaseItem record.
        # This keeps track of cumulative damaged goods for this purchase item.

        item.save(update_fields=['received_qty', 'damaged_qty'])
        # Saves the updated receiving quantities in SupplierPurchaseItem.
        # These values will be used during future partial receiving operations.

    # After processing all frontend entries, check the overall purchase status.

    all_done = all(
        (i.received_qty + i.damaged_qty) >= i.ordered_qty
        for i in items_by_id.values()
    )
    # items_by_id.values() returns all SupplierPurchaseItem objects.
    # For every item, adds cumulative accepted and damaged quantities.
    # Compares the total processed quantity against its ordered quantity.
    #
    # all() returns True only when every purchase item is fully processed.
    # If even one item is incomplete, it returns False.

    purchase.status = 'RECEIVED' if all_done else 'PARTIALLY_RECEIVED'
    # If every purchase item is fully processed, mark the purchase RECEIVED.
    # Otherwise, mark it PARTIALLY_RECEIVED.

    purchase.save(update_fields=['status'])
    # Saves the updated purchase status in the SupplierPurchase table.

    return purchase
    # Returns the updated SupplierPurchase object to the calling view.
