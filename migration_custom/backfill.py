import logging


_logger = logging.getLogger(__name__)


def backfill_purchase_sequence_types(cr):
    cr.execute(
        """
        UPDATE purchase_order AS po
           SET purchase_sequence_type_id = pr.purchase_sequence_type_id
          FROM purchase_requisition AS pr
         WHERE po.requisition_id = pr.id
           AND po.purchase_sequence_type_id IS NULL
           AND pr.purchase_sequence_type_id IS NOT NULL
        """
    )
    _logger.info("Updated %s purchase orders with purchase sequence type", cr.rowcount)

    cr.execute(
        """
        UPDATE packing_lists AS pl
           SET purchase_sequence_type_id = pr.purchase_sequence_type_id
          FROM purchase_order AS po
          JOIN purchase_requisition AS pr ON pr.id = po.requisition_id
         WHERE pl.purchase_order_id = po.id
           AND pl.purchase_sequence_type_id IS NULL
           AND pr.purchase_sequence_type_id IS NOT NULL
        """
    )
    _logger.info("Updated %s packing lists with purchase sequence type", cr.rowcount)

    cr.execute(
        """
        UPDATE stock_picking AS sp
           SET purchase_sequence_type_id = pr.purchase_sequence_type_id
          FROM packing_lists AS pl
          JOIN purchase_order AS po ON po.id = pl.purchase_order_id
          JOIN purchase_requisition AS pr ON pr.id = po.requisition_id
         WHERE sp.packing_lists_id = pl.id
           AND sp.purchase_sequence_type_id IS NULL
           AND pr.purchase_sequence_type_id IS NOT NULL
        """
    )
    _logger.info("Updated %s stock pickings with purchase sequence type", cr.rowcount)

    # cr.execute(
    #     """
    #     UPDATE stock_picking AS sp
    #        SET purchase_sequence_type_id = pr.purchase_sequence_type_id
    #       FROM stock_move AS sm
	# 	  JOIN purchase_order_line AS pol ON pol.id = sm.purchase_line_id
    #       JOIN purchase_order AS po ON po.id = pol.order_id
    #       JOIN purchase_requisition AS pr ON pr.id = po.requisition_id
    #      WHERE sm.picking_id = sp.id
    #        AND sp.purchase_sequence_type_id IS NULL
    #        AND pr.purchase_sequence_type_id IS NOT NULL
    #     """
    # )
    # _logger.info("Updated %s stock pickings(production-sub-con) with purchase sequence type", cr.rowcount)


def post_init_hook(env):
    backfill_purchase_sequence_types(env.cr)
