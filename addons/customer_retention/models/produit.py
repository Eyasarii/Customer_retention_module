from odoo import models, fields


class Produit(models.Model):
    _name = 'customer_retention.produit'
    _description = 'Produit indépendant (module Customer Retention)'

    name = fields.Char(string="Désignation", required=True)
    prix = fields.Float(string="Prix unitaire")
    actif = fields.Boolean(string="Actif", default=True)

    fournisseur_id = fields.Many2one('res.partner', string="Fournisseur")
