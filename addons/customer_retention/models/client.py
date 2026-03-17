import logging
from datetime import timedelta

from odoo import api, fields, models, _

_logger = logging.getLogger(__name__)


class Client(models.Model):
    """
    Modèle central : customer_retention.client
    Table indépendante pour gérer les clients du module de rétention.
    Lien optionnel vers res.partner pour récupérer les données Odoo.
    """
    _name = 'customer_retention.client'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _description = 'Client (module Customer Retention)'
    _order = 'name'

    # ==========================================================================
    # CHAMPS DE BASE
    # ==========================================================================

    name = fields.Char(string="Nom", required=True, tracking=True)
    code_client = fields.Char(string="Code interne")
    email = fields.Char(string="E-mail")
    phone = fields.Char(string="Téléphone")
    date_inscription = fields.Date(string="Date d'inscription")
    active = fields.Boolean(string="Actif", default=True)

    # Lien optionnel vers res.partner (pour récupérer données Ventes/Compta/CRM)
    partner_id = fields.Many2one(
        'res.partner',
        string="Partenaire Odoo (optionnel)",
        help="Liez un contact Odoo pour calculer le score automatiquement "
             "à partir des ventes, factures et CRM.",
        ondelete='set null',
    )

    company_id = fields.Many2one(
        'res.company',
        string="Société",
        default=lambda self: self.env.company,
    )

    # ==========================================================================
    # CHAMPS DE RÉTENTION
    # ==========================================================================

    retention_score = fields.Integer(
        string="Score de Rétention",
        default=50,
        tracking=True,
        help="Score de rétention client de 0 à 100. "
             "Plus le score est élevé, plus le client est fidèle.",
    )
    previous_retention_score = fields.Integer(
        string="Score Précédent",
        default=50,
    )
    retention_level = fields.Selection(
        selection=[
            ('critical', '🔴 Urgence Absolue'),
            ('warning', '🟠 À Surveiller'),
            ('stable', '🟡 Stable'),
            ('ambassador', '🟢 Ambassadeur'),
        ],
        string="Niveau de Rétention",
        compute='_compute_retention_level',
        store=True,
        group_expand='_group_expand_retention_level',
    )
    retention_trend = fields.Selection(
        selection=[
            ('up', '↗ En hausse'),
            ('stable', '→ Stable'),
            ('down', '↘ En baisse'),
        ],
        string="Tendance",
        compute='_compute_retention_trend',
        store=True,
    )
    last_score_update = fields.Datetime(
        string="Dernière Mise à Jour du Score",
        readonly=True,
    )
    retention_note = fields.Html(
        string="Notes de Rétention",
        help="Notes manuelles sur la fidélisation du client.",
    )

    # Indicateurs stockés
    days_since_last_order = fields.Integer(string="Jours depuis dernière cmd")
    last_order_date = fields.Date(string="Date dernière commande")
    order_count_12m = fields.Integer(string="Commandes (12 mois)")
    total_revenue = fields.Float(string="CA Total Facturé")
    overdue_invoice_count = fields.Integer(string="Factures en retard")
    overdue_invoice_amount = fields.Float(string="Montant en retard")
    active_opportunity_count = fields.Integer(string="Opportunités actives")

    # Lien inverse vers les scores et alertes
    score_ids = fields.One2many(
        'retention.score', 'client_id', string="Historique des Scores",
    )
    alert_ids = fields.One2many(
        'retention.alert', 'client_id', string="Alertes",
    )

    # ==========================================================================
    # COMPUTED METHODS
    # ==========================================================================

    @api.depends('retention_score')
    def _compute_retention_level(self):
        for client in self:
            score = client.retention_score
            if score < 20:
                client.retention_level = 'critical'
            elif score < 50:
                client.retention_level = 'warning'
            elif score <= 80:
                client.retention_level = 'stable'
            else:
                client.retention_level = 'ambassador'

    @api.model
    def _group_expand_retention_level(self, levels, domain, order):
        """Assure que les 4 colonnes Kanban sont toujours visibles."""
        return [key for key, val in type(self).retention_level.selection]

    @api.depends('retention_score', 'previous_retention_score')
    def _compute_retention_trend(self):
        for client in self:
            diff = client.retention_score - client.previous_retention_score
            if diff > 5:
                client.retention_trend = 'up'
            elif diff < -5:
                client.retention_trend = 'down'
            else:
                client.retention_trend = 'stable'

    # ==========================================================================
    # LOGIQUE MÉTIER — Collecte de données & Calcul du Score
    # ==========================================================================

    def _collect_partner_data(self):
        """
        Collecte les données comportementales depuis les modules Odoo
        via le lien partner_id (si disponible).
        Retourne un dictionnaire avec les indicateurs.
        """
        self.ensure_one()
        partner = self.partner_id

        result = {
            'days_since_last_order': 999,
            'last_order_date': False,
            'order_count_12m': 0,
            'total_revenue': 0.0,
            'overdue_invoice_count': 0,
            'overdue_invoice_amount': 0.0,
            'paid_invoice_count': 0,
            'active_opportunity_count': 0,
            'won_opportunity_count': 0,
            'oldest_overdue_days': 0,
        }

        if not partner:
            return result

        today = fields.Date.today()
        twelve_months_ago = today - timedelta(days=365)

        # --- VENTES (sale.order) ---
        SaleOrder = self.env['sale.order'].sudo()
        try:
            orders = SaleOrder.search([
                ('partner_id', '=', partner.id),
                ('state', 'in', ['sale', 'done']),
            ], order='date_order desc')

            if orders and orders[0].date_order:
                last_order_date = orders[0].date_order.date()
                result['last_order_date'] = last_order_date
                result['days_since_last_order'] = (today - last_order_date).days

            result['order_count_12m'] = len(orders.filtered(
                lambda o: o.date_order and o.date_order.date() >= twelve_months_ago
            ))
        except Exception as e:
            _logger.warning('[Retention] Ventes indisponibles pour %s: %s', self.name, str(e))

        # --- COMPTABILITÉ (account.move) ---
        AccountMove = self.env['account.move'].sudo()
        try:
            posted_invoices = AccountMove.search([
                ('partner_id', '=', partner.id),
                ('move_type', '=', 'out_invoice'),
                ('state', '=', 'posted'),
            ])
            result['total_revenue'] = sum(posted_invoices.mapped('amount_total_signed'))

            overdue = AccountMove.search([
                ('partner_id', '=', partner.id),
                ('move_type', '=', 'out_invoice'),
                ('payment_state', 'in', ['not_paid', 'partial']),
                ('invoice_date_due', '<', today),
                ('state', '=', 'posted'),
            ])
            result['overdue_invoice_count'] = len(overdue)
            result['overdue_invoice_amount'] = sum(overdue.mapped('amount_residual_signed'))

            if overdue:
                due_dates = overdue.mapped('invoice_date_due')
                if due_dates:
                    result['oldest_overdue_days'] = (today - min(due_dates)).days

            result['paid_invoice_count'] = AccountMove.search_count([
                ('partner_id', '=', partner.id),
                ('move_type', '=', 'out_invoice'),
                ('payment_state', '=', 'paid'),
                ('state', '=', 'posted'),
            ])
        except Exception as e:
            _logger.warning('[Retention] Comptabilité indisponible pour %s: %s', self.name, str(e))

        # --- CRM (crm.lead) ---
        CrmLead = self.env['crm.lead'].sudo()
        try:
            result['active_opportunity_count'] = CrmLead.search_count([
                ('partner_id', '=', partner.id),
                ('active', '=', True),
                ('stage_id.is_won', '=', False),
            ])
            result['won_opportunity_count'] = CrmLead.search_count([
                ('partner_id', '=', partner.id),
                ('stage_id.is_won', '=', True),
            ])
        except Exception as e:
            _logger.warning('[Retention] CRM indisponible pour %s: %s', self.name, str(e))

        return result

    def _calculate_retention_score(self, data):
        """
        Calcule le score de rétention basé sur les données comportementales.
        Retourne le score (int) et le détail des points par composante.
        """
        score = 50  # Base
        points_order = 0
        points_payment = 0
        points_crm = 0
        points_revenue = 0

        # ==== 1. FRÉQUENCE DE COMMANDES (+/- 30 pts) ====
        days = data['days_since_last_order']
        if days <= 30:
            points_order += 20
        elif days <= 60:
            points_order += 10
        elif days <= 90:
            points_order += 3
        elif days <= 180:
            points_order -= 10
        elif days < 999:
            points_order -= 20
        else:
            points_order -= 15

        count = data['order_count_12m']
        if count >= 12:
            points_order += 10
        elif count >= 6:
            points_order += 5
        elif count >= 2:
            points_order += 2

        # ==== 2. COMPORTEMENT DE PAIEMENT (+/- 30 pts) ====
        overdue = data['overdue_invoice_count']
        if overdue >= 3:
            points_payment -= 25
        elif overdue == 2:
            points_payment -= 15
        elif overdue == 1:
            points_payment -= 10

        if overdue > 0 and data['oldest_overdue_days'] > 90:
            points_payment -= 5
        elif overdue == 0:
            paid = data['paid_invoice_count']
            if paid >= 5:
                points_payment += 15
            elif paid >= 1:
                points_payment += 10

        # ==== 3. ACTIVITÉ CRM (+15 pts) ====
        if data['active_opportunity_count'] > 0:
            points_crm += 10
        if data['won_opportunity_count'] >= 3:
            points_crm += 5

        # ==== 4. CHIFFRE D'AFFAIRES (+10 pts) ====
        rev = data['total_revenue']
        if rev > 50000:
            points_revenue += 10
        elif rev > 20000:
            points_revenue += 7
        elif rev > 10000:
            points_revenue += 5
        elif rev > 5000:
            points_revenue += 3

        final_score = max(0, min(100, score + points_order + points_payment + points_crm + points_revenue))

        return final_score, {
            'score_order_frequency': points_order,
            'score_payment_behavior': points_payment,
            'score_crm_activity': points_crm,
            'score_revenue': points_revenue,
        }

    # ==========================================================================
    # ACTIONS
    # ==========================================================================

    def action_compute_retention_score(self):
        """Bouton : Recalculer le score de rétention pour ce client."""
        for client in self:
            data = client._collect_partner_data()
            new_score, breakdown = client._calculate_retention_score(data)

            old_score = client.retention_score
            client.write({
                'previous_retention_score': old_score,
                'retention_score': new_score,
                'last_score_update': fields.Datetime.now(),
                'days_since_last_order': data['days_since_last_order'],
                'last_order_date': data['last_order_date'],
                'order_count_12m': data['order_count_12m'],
                'total_revenue': data['total_revenue'],
                'overdue_invoice_count': data['overdue_invoice_count'],
                'overdue_invoice_amount': data['overdue_invoice_amount'],
                'active_opportunity_count': data['active_opportunity_count'],
            })

            # Créer une alerte si le score passe sous 40
            if new_score < 40 and old_score >= 40:
                self.env['retention.alert'].sudo()._create_alert(
                    client, new_score, old_score
                )

        return True

    # ==========================================================================
    # CRON JOBS
    # ==========================================================================

    @api.model
    def _cron_compute_all_retention_scores(self):
        """Cron quotidien : Recalcule les scores de tous les clients actifs."""
        _logger.info('[Retention] Démarrage du recalcul quotidien...')

        clients = self.sudo().search([('active', '=', True)])

        count = 0
        for client in clients:
            try:
                data = client._collect_partner_data()
                new_score, breakdown = client._calculate_retention_score(data)

                old_score = client.retention_score
                client.write({
                    'previous_retention_score': old_score,
                    'retention_score': new_score,
                    'last_score_update': fields.Datetime.now(),
                    'days_since_last_order': data['days_since_last_order'],
                    'last_order_date': data['last_order_date'],
                    'order_count_12m': data['order_count_12m'],
                    'total_revenue': data['total_revenue'],
                    'overdue_invoice_count': data['overdue_invoice_count'],
                    'overdue_invoice_amount': data['overdue_invoice_amount'],
                    'active_opportunity_count': data['active_opportunity_count'],
                })

                # Créer une alerte si le score chute sous 40
                if new_score < 40 and old_score >= 40:
                    self.env['retention.alert'].sudo()._create_alert(
                        client, new_score, old_score
                    )

                # Aussi mettre à jour / créer le score dans retention.score
                existing_score = self.env['retention.score'].sudo().search([
                    ('client_id', '=', client.id),
                ], limit=1, order='score_date desc')

                score_vals = {
                    'previous_score': old_score,
                    'score': new_score,
                    'score_date': fields.Datetime.now(),
                    'days_since_last_order': data['days_since_last_order'],
                    'last_order_date': data['last_order_date'],
                    'order_count_12m': data['order_count_12m'],
                    'total_revenue': data['total_revenue'],
                    'overdue_invoice_count': data['overdue_invoice_count'],
                    'overdue_invoice_amount': data['overdue_invoice_amount'],
                    'active_opportunity_count': data['active_opportunity_count'],
                    'paid_invoice_count': data.get('paid_invoice_count', 0),
                    'won_opportunity_count': data.get('won_opportunity_count', 0),
                    **breakdown,
                }

                if existing_score:
                    existing_score.write(score_vals)
                else:
                    score_vals['client_id'] = client.id
                    self.env['retention.score'].sudo().create(score_vals)

                count += 1
            except Exception as e:
                _logger.error(
                    '[Retention] Erreur pour %s (ID %s): %s',
                    client.name, client.id, str(e)
                )

        _logger.info('[Retention] Recalcul terminé. %s clients mis à jour.', count)

    @api.model
    def _cron_send_retention_alerts(self):
        """Cron hebdomadaire : Envoie un email récapitulatif aux managers."""
        _logger.info('[Retention] Envoi des alertes hebdomadaires...')

        # Chercher les clients critiques
        critical_clients = self.sudo().search([
            ('retention_score', '<', 30),
            ('active', '=', True),
        ], order='retention_score asc', limit=50)

        if not critical_clients:
            _logger.info("[Retention] Aucun client critique. Pas d'alerte.")
            return

        # Trouver les managers rétention
        managers = self.env.ref(
            'customer_retention.group_retention_manager',
            raise_if_not_found=False,
        )
        if managers:
            recipients = managers.users.filtered(lambda u: u.email)
        else:
            recipients = self.env['res.users'].sudo().search([
                ('groups_id', 'in', [self.env.ref('base.group_system').id]),
            ], limit=3).filtered(lambda u: u.email)

        if not recipients:
            _logger.warning('[Retention] Aucun destinataire trouvé.')
            return

        # Construire le tableau HTML
        rows = ""
        for c in critical_clients:
            color = '#dc3545' if c.retention_score < 20 else '#fd7e14'
            trend_map = {'down': '↘', 'stable': '→', 'up': '↗'}
            trend_icon = trend_map.get(c.retention_trend, '→')

            rows += (
                '<tr>'
                f'<td style="padding:8px;border-bottom:1px solid #eee;">{c.name}</td>'
                f'<td style="padding:8px;border-bottom:1px solid #eee;text-align:center;">'
                f'<span style="background-color:{color};color:white;padding:3px 10px;'
                f'border-radius:12px;font-weight:bold;">{c.retention_score}/100</span></td>'
                f'<td style="padding:8px;border-bottom:1px solid #eee;text-align:center;">'
                f'{trend_icon}</td>'
                f'<td style="padding:8px;border-bottom:1px solid #eee;">'
                f'{c.overdue_invoice_count} facture(s)</td>'
                f'<td style="padding:8px;border-bottom:1px solid #eee;">'
                f'{c.days_since_last_order} jours</td>'
                '</tr>'
            )

        body_html = f"""
        <div style="font-family:Arial,sans-serif;max-width:800px;margin:0 auto;">
            <div style="background:linear-gradient(135deg,#dc3545,#fd7e14);
                        padding:20px;border-radius:10px 10px 0 0;">
                <h2 style="color:white;margin:0;">
                    🚨 Rapport de Rétention Hebdomadaire
                </h2>
                <p style="color:#ffe0e0;margin:5px 0 0;">
                    {len(critical_clients)} client(s) avec un score inférieur à 30/100
                </p>
            </div>
            <div style="background:#fff;padding:20px;border:1px solid #ddd;
                        border-top:none;border-radius:0 0 10px 10px;">
                <table style="width:100%;border-collapse:collapse;">
                    <thead>
                        <tr style="background:#f8f9fa;">
                            <th style="padding:10px;text-align:left;
                                       border-bottom:2px solid #dee2e6;">Client</th>
                            <th style="padding:10px;text-align:center;
                                       border-bottom:2px solid #dee2e6;">Score</th>
                            <th style="padding:10px;text-align:center;
                                       border-bottom:2px solid #dee2e6;">Tendance</th>
                            <th style="padding:10px;text-align:left;
                                       border-bottom:2px solid #dee2e6;">Retard</th>
                            <th style="padding:10px;text-align:left;
                                       border-bottom:2px solid #dee2e6;">Dernière Cmd</th>
                        </tr>
                    </thead>
                    <tbody>{rows}</tbody>
                </table>
                <div style="margin-top:20px;padding:15px;background:#fff3cd;
                            border-radius:8px;border-left:4px solid #ffc107;">
                    <strong>💡 Action recommandée :</strong>
                    Contactez ces clients dans les plus brefs délais.
                </div>
            </div>
        </div>
        """

        subject = _(
            '🚨 Alerte Rétention - %s client(s) en danger',
            len(critical_clients),
        )

        for user in recipients:
            try:
                mail = self.env['mail.mail'].sudo().create({
                    'subject': subject,
                    'email_to': user.email,
                    'body_html': body_html,
                    'auto_delete': True,
                })
                mail.send()
                _logger.info('[Retention] Email envoyé à %s', user.email)
            except Exception as e:
                _logger.error('[Retention] Échec envoi à %s: %s', user.email, str(e))

        _logger.info('[Retention] Alertes hebdomadaires traitées.')
