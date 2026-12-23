from odoo import models, fields, api


class ProductGroup(models.Model):
    _name = "product.group"
    _description = "Product Group"

    name = fields.Char('Name', required=True)
    code = fields.Char('Code')

class ProductColor(models.Model):
    _name = "product.color"
    _description = "Product Color"

    name = fields.Char('Name', required=True)


class ProductGrade(models.Model):
    _name = "product.grade"
    _description = "Product Grade"

    name = fields.Char('Name', required=True)


class ProductSize(models.Model):
    _name = "product.size"
    _description = "Product Size"

    name = fields.Float('Name', required=True)


class ProductThick(models.Model):
    _name = "product.thick"
    _description = "Product Thick"

    name = fields.Float('Name', required=True)

class ProductWidth(models.Model):
    _name = "product.width"
    _description = "Product Width"

    name = fields.Float('Name', required=True)

class ProductDensity(models.Model):
    _name = "product.density"
    _description = "Product Density"

    name = fields.Float('Name', required=True)

class ProductClass(models.Model):
    _name = "product.class"
    _description = "Product Class"

    name = fields.Char('Name', required=True)
    code = fields.Char('Code')

class ProductBrand(models.Model):
    _name = "product.brand"
    _description = "Product Brand"

    name = fields.Char('Name', required=True)

class ProductCoating(models.Model):
    _name = "product.coating"
    _description = "Product Coating"

    name = fields.Char('Name', required=True)

class ProductModel(models.Model):
    _name = "product.model"
    _description = "Product Model"

    name = fields.Char('Name', required=True)

# class PrintCategory(models.Model):
#     _name = "print.product.category"
#     _description = "Printed Product Category"
#
#     name = fields.Char('Name', required=True)

