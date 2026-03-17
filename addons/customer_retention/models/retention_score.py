import logging
from datetime import timedelta

from odoo import api, fields, models, _

_logger = logging.getLogger(__name__)


class RetentionScore(models.Model):
    """
    Modèle personnalisé : retention.score
    Table propre pour stocker les scores de rétention avec historique.
    Liée à res.partner via un Many2one.
    """
    _name = 'retention.score'
    _description = 'Score de Rétention Client'
    _order = 'score_date desc, id desc'
    _rec_name = 'partner_id'


    partner_id = fields.Many2one(
        'res.partner',
        string="Client",
        required=True,
        ondelete='cascade',
        index=True,
    )
    score = fields.Integer(
        string="Score",
        default=50,
        help="Score de rétention de 0 à 100",
    )
    previous_score = fields.Integer(
        string="Score Précédent",
        default=50,
    )
    level = fields.Selection(
        selection=[
            ('critical', '🔴 Urgence Absolue'),
            ('warning', '🟠 À Surveiller'),
            ('stable', '🟡 Stable'),
            ('ambassador', '🟢 Ambassadeur'),
        ],
        string="Niveau",
        compute='_compute_level',
        store=True,
        group_expand='_group_expand_level',
    )
    trend = fields.Selection(
        selection=[
            ('up', '↗ En hausse'),
            ('stable', '→ Stable'),
            ('down', '↘ En baisse'),
        ],
        string="Tendance",
        compute='_compute_trend',
        store=True,
    )
    score_date = fields.Datetime(
        string="Date du Calcul",
        default=fields.Datetime.now,
        readonly=True,
    )
    note = fields.Html(
        string="Notes",
        help="Notes manuelles sur la fidélisation du client.",
    )
    company_id = fields.Many2one(
        'res.company',
        string="Société",
        default=lambda self: self.env.company,
    )

    # Indicateurs stockés dans NOTRE table (pas calculés à la volée)
    days_since_last_order = fields.Integer(string="Jours depuis dernière cmd")
    last_order_date = fields.Date(string="Date dernière commande")
    order_count_12m = fields.Integer(string="Commandes (12 mois)")
    total_revenue = fields.Float(string="CA Total Facturé")
    overdue_invoice_count = fields.Integer(string="Factures en retard")
    overdue_invoice_amount = fields.Float(string="Montant en retard")
    active_opportunity_count = fields.Integer(string="Opportunités actives")
    paid_invoice_count = fields.Integer(string="Factures payées")
    won_opportunity_count = fields.Integer(string="Opportunités gagnées")

    # Score breakdown (détail du calcul pour transparence)
    score_order_frequency = fields.Integer(string="Points Commandes")
    score_payment_behavior = fields.Integer(string="Points Paiement")
    score_crm_activity = fields.Integer(string="Points CRM")
    score_revenue = fields.Integer(string="Points CA")

    # ==========================================================================
    # COMPUTED METHODS
    # ==========================================================================

    @api.depends('score')
    def _compute_level(self):
        for record in self:
            if record.score < 20:
                record.level = 'critical'
            elif record.score < 50:
                record.level = 'warning'
            elif record.score <= 80:
                record.level = 'stable'
            else:
                record.level = 'ambassador'

    @api.model
    def _group_expand_level(self, levels, domain, order):
        """Assure que les 4 colonnes Kanban sont toujours visibles."""
        return [key for key, val in type(self).level.selection]

    @api.depends('score', 'previous_score')
    def _compute_trend(self):
        for record in self:
            diff = record.score - record.previous_score
            if diff > 5:
                record.trend = 'up'
            elif diff < -5:
                record.trend = 'down'
            else:
                record.trend = 'stable'

    # ==========================================================================
    # LOGIQUE MÉTIER — Calcul du Score
    # ==========================================================================

    def _collect_partner_data(self, partner):
        """
        Collecte toutes les données comportementales du client
        depuis les modules Ventes, Comptabilité et CRM.
        Retourne un dictionnaire avec les indicateurs.
        """
        today = fields.Date.today()
        twelve_months_ago = today - timedelta(days=365)

        # --- VENTES (sale.order) ---
        orders = self.env['sale.order'].sudo().search([
            ('partner_id', '=', partner.id),
            ('state', 'in', ['sale', 'done']),
        ], order='date_order desc')

        last_order_date = False
        days_since = 999
        if orders and orders[0].date_order:
            last_order_date = orders[0].date_order.date()
            days_since = (today - last_order_date).days

        order_count = len(orders.filtered(
            lambda o: o.date_order and o.date_order.date() >= twelve_months_ago
        ))

        # --- COMPTABILITÉ (account.move) ---
        posted_invoices = self.env['account.move'].sudo().search([
            ('partner_id', '=', partner.id),
            ('move_type', '=', 'out_invoice'),
            ('state', '=', 'posted'),
        ])
        total_revenue = sum(posted_invoices.mapped('amount_total_signed'))

        overdue = self.env['account.move'].sudo().search([
            ('partner_id', '=', partner.id),
            ('move_type', '=', 'out_invoice'),
            ('payment_state', 'in', ['not_paid', 'partial']),
            ('invoice_date_due', '<', today),
            ('state', '=', 'posted'),
        ])
        overdue_count = len(overdue)
        overdue_amount = sum(overdue.mapped('amount_residual_signed'))

        paid_count = self.env['account.move'].sudo().search_count([
            ('partner_id', '=', partner.id),
            ('move_type', '=', 'out_invoice'),
            ('payment_state', '=', 'paid'),
            ('state', '=', 'posted'),
        ])

        # --- CRM (crm.lead) ---
        active_opps = self.env['crm.lead'].sudo().search_count([
            ('partner_id', '=', partner.id),
            ('active', '=', True),
            ('stage_id.is_won', '=', False),
        ])
        won_opps = self.env['crm.lead'].sudo().search_count([
            ('partner_id', '=', partner.id),
            ('stage_id.is_won', '=', True),
        ])

        # Oldest overdue date
        oldest_overdue_days = 0
        if overdue:
            due_dates = overdue.mapped('invoice_date_due')
            if due_dates:
                oldest_overdue_days = (today - min(due_dates)).days

        return {
            'days_since_last_order': days_since,
            'last_order_date': last_order_date,
            'order_count_12m': order_count,
            'total_revenue': total_revenue,
            'overdue_invoice_count': overdue_count,
            'overdue_invoice_amount': overdue_amount,
            'paid_invoice_count': paid_count,
            'active_opportunity_count': active_opps,
            'won_opportunity_count': won_opps,
            'oldest_overdue_days': oldest_overdue_days,
        }

    def _calculate_score(self, data):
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

    def action_recalculate(self):
        """Bouton: Recalculer le score pour cet enregistrement."""
        for record in self:
            data = record._collect_partner_data(record.partner_id)
            new_score, breakdown = record._calculate_score(data)

            record.write({
                'previous_score': record.score,
                'score': new_score,
                'score_date': fields.Datetime.now(),
                'days_since_last_order': data['days_since_last_order'],
                'last_order_date': data['last_order_date'],
                'order_count_12m': data['order_count_12m'],
                'total_revenue': data['total_revenue'],
                'overdue_invoice_count': data['overdue_invoice_count'],
                'overdue_invoice_amount': data['overdue_invoice_amount'],
                'active_opportunity_count': data['active_opportunity_count'],
                'paid_invoice_count': data['paid_invoice_count'],
                'won_opportunity_count': data['won_opportunity_count'],
                **breakdown,
            })
        return True

    # ==========================================================================
    # CRON JOBS
    # ==========================================================================

    @api.model
    def _cron_compute_all_scores(self):
        """Cron quotidien : Recalcule les scores de tous les clients."""
        _logger.info('[Retention] Démarrage du recalcul quotidien...')

        partners = self.env['res.partner'].sudo().search([
            ('customer_rank', '>', 0),
        ])

        count = 0
        for partner in partners:
            try:
                # Chercher le score existant ou en créer un nouveau
                existing = self.sudo().search([
                    ('partner_id', '=', partner.id),
                ], limit=1, order='score_date desc')

                data = self._collect_partner_data(partner)
                new_score, breakdown = self._calculate_score(data)

                if existing:
                    old_score = existing.score
                    existing.write({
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
                        'paid_invoice_count': data['paid_invoice_count'],
                        'won_opportunity_count': data['won_opportunity_count'],
                        **breakdown,
                    })

                    # Créer une alerte si le score passe sous 40
                    if new_score < 40 and old_score >= 40:
                        self.env['retention.alert'].sudo()._create_alert(
                            partner, new_score, old_score
                        )
                else:
                    self.sudo().create({
                        'partner_id': partner.id,
                        'score': new_score,
                        'previous_score': 50,
                        'score_date': fields.Datetime.now(),
                        'days_since_last_order': data['days_since_last_order'],
                        'last_order_date': data['last_order_date'],
                        'order_count_12m': data['order_count_12m'],
                        'total_revenue': data['total_revenue'],
                        'overdue_invoice_count': data['overdue_invoice_count'],
                        'overdue_invoice_amount': data['overdue_invoice_amount'],
                        'active_opportunity_count': data['active_opportunity_count'],
                        'paid_invoice_count': data['paid_invoice_count'],
                        'won_opportunity_count': data['won_opportunity_count'],
                        **breakdown,
                    })

                count += 1
            except Exception as e:
                _logger.error(
                    '[Retention] Erreur pour %s (ID %s): %s',
                    partner.name, partner.id, str(e)
                )

        _logger.info('[Retention] Recalcul terminé. %s clients mis à jour.', count)

    @api.model
    def _cron_send_weekly_alerts(self):
        """Cron hebdomadaire : Envoie un email récapitulatif aux managers."""
        _logger.info('[Retention] Envoi des alertes hebdomadaires...')

        # Chercher les scores critiques
        critical_scores = self.sudo().search([
            ('score', '<', 30),
        ], order='score asc', limit=50)

        if not critical_scores:
            _logger.info('[Retention] Aucun client critique. Pas d\'alerte.')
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
        for rec in critical_scores:
            color = '#dc3545' if rec.score < 20 else '#fd7e14'
            trend_map = {'down': '↘', 'stable': '→', 'up': '↗'}
            trend_icon = trend_map.get(rec.trend, '→')

            rows += (
                '<tr>'
                f'<td style="padding:8px;border-bottom:1px solid #eee;">{rec.partner_id.name}</td>'
                f'<td style="padding:8px;border-bottom:1px solid #eee;text-align:center;">'
                f'<span style="background-color:{color};color:white;padding:3px 10px;'
                f'border-radius:12px;font-weight:bold;">{rec.score}/100</span></td>'
                f'<td style="padding:8px;border-bottom:1px solid #eee;text-align:center;">'
                f'{trend_icon}</td>'
                f'<td style="padding:8px;border-bottom:1px solid #eee;">'
                f'{rec.overdue_invoice_count} facture(s)</td>'
                f'<td style="padding:8px;border-bottom:1px solid #eee;">'
                f'{rec.days_since_last_order} jours</td>'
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
                    {len(critical_scores)} client(s) avec un score inférieur à 30/100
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
            len(critical_scores),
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
