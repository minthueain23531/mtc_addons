import {registry} from "@web/core/registry";

import {Component, onWillStart, useState} from "@odoo/owl";
import {Layout} from "@web/search/layout";
import {Header} from "./components/header/header";
import { formatCurrency } from "@web/core/currency";
import { useService } from "@web/core/utils/hooks";

class ComparisonView extends Component {
    static template = "innovix_purchase_supplier_comparison.ComparisonView";
    static components = {Layout,Header};

    setup() {
        this.formatCurrency = formatCurrency;
        this.action = useService("action");
        this.state = useState({
            record:{},
            colTableData:[
                {id:1,field:'vendor_id.display_name','label':'Supplier Name 供應商 : '},
                {id:2,field:'vendor_id.supplier_mill_name','label':'Mill 工廠 : '},
                {id:3,field:'purchase_requisition.country_id.name','label':'Country Origin 產地 : '},
                {id:4,field:'purchase_requisition.trade_term_id.name','label':'Trade Terms 贸易条件 :'},
                {id:5,field:'purchase_requisition.vendor_id.property_payment_term_id.name','label':'Payment Term 付款方式 : '},
                {id:6,field:'purchase_requisition.shipment','label':'Shipment Date 裝運日期 : '},
                {id:7,field:'tax_non_tax','label':'Tax Or Non-Tax 税或非税 : '},
                {id:8,field:'purchase_requisition.invoice_method.name','label': 'Invoicing Method ：' },
                {id:9,field:'purchase_requisition.price_validity','label':'Price Validity 價格有效期 : '},
                {id:10,field:'currency_id.display_name','label':'Currency 貨幣 : '},
                {id:11,field:'purchase_requisition.reason','label':'Remark 備註 :'},
                {id:12,field:'date_end','label':'Quotation date 報價日期 : '},
                {id:13,field:'display_name','label':'PA No : '},
                {id:14,field:'total_landed_cost','label':'Landed Cost 总成本 :'},
            ],
            rowTableData:[
                {id:1,field:'row_no',label:'No 序號'},
                {id:2,field:'product_id.display_name',label:'Description 產品名稱'},
                {id:3,field:'requisition_id.name',label:'PR No'},
                {id:4,field:'requisition_id.date',label:'Request Date'},
                {id:5,field:'requisition_id.required_date',label:'Required Date'},
//                {id:6,field:'picking_type_id.display_name',label:'Use Location'},
                {id:7,field:'unit.display_name',label:'Unit 單位'},
                {id:8,field:'qty',label:'Qty 數量'},
                {id:9,field:'theoretical_qty',label:'Stock Balance'},
                {id:10,field:'unit_price',label:'Old Price'},
            ],
            selectionTableData:[
                {id:1,field:'line.price','label':'Price 價格: '},
                {id:2,field:'line.quantity','label':'Quality 質量: '},
                {id:3,field:'line.service','label':'Service 服務:'},
                {id:4,field:'line.on_time_delivery','label':'On-Time delivery 準時交貨:'},
                {id:5,field:'line.activities','label':'After sale/service activities 售後服務: '},
                {id:6,field:'line.other','label':'Other 其他: '},
                {id:0,field:'line.total','label':'Total Score 總評分: '},
            ],
        })
        this.ormService = this.env.services.orm;
        onWillStart(async () => {
            await this.getComparisonData()
        });
    }

    getCurrentProduct(line_ids,request_line){
        let data = line_ids.filter(line=>line.product_id.id === request_line.product_id.id);
        alert(data);
        return data;
    }

    async getComparisonData() {
        const context = this.props.action.context;
        const activeId = context.active_id;
        const activeModel = context.active_model;
        let record =await this.ormService.call(activeModel, "get_comparison_data", [activeId]);
        this.state.record=record[0];
    }

    async executePdfAction() {
        await this.action.doActionButton({
            type: "object",
            resModel: 'purchase.supplier.comparison',
            resId: this.state.record.id,
            context: {state: this.state},
            name: "print_comparison_report_template",
       });
       return true;
    }
}

// remember the tag name we put in the first step
registry.category("actions").add("innovix_purchase_supplier_comparison.ComparisonView", ComparisonView);
