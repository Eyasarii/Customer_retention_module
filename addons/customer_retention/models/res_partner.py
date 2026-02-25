import logging
from datetime import timedelta

from odoo import api, fields, models, _

_logger = logging.getLogger(__name__)


class ResPartner(models.Model):
    _inherit = 'res.partner'

    # ==========================================================================
    # RETENTION SCORE FIELDS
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
            ('critical', 'Urgence Absolue'),
            ('warning', 'À Surveiller'),
            ('stable', 'Stable'),
            ('ambassador', 'Ambassadeur'),
        ],
        string="Niveau de Rétention",
        compute='_compute_retention_level',
        store=True,
        group_expand='_group_expand_retention_level',
        help="Niveau de rétention déterminé automatiquement par le score.",
    )
    retention_trend = fields.Selection(
        selection=[
            ('up', 'En hausse'),
            ('stable', 'Stable'),
            ('down', 'En baisse'),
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

    # ==========================================================================
    # COMPUTED DISPLAY FIELDS
    # ==========================================================================

    days_since_last_order = fields.Integer(
        string="Jours depuis dernière commande",
        compute='_compute_order_stats',
    )
    last_order_date = fields.Date(
        string="Date dernière commande",
        compute='_compute_order_stats',
    )
    order_count_12m = fields.Integer(
        string="Commandes (12 mois)",
        compute='_compute_order_stats',
    )
    total_revenue = fields.Float(
        string="Revenu Total Facturé",
        compute='_compute_invoice_stats',
    )
    overdue_invoice_count = fields.Integer(
        string="Factures en retard",
        compute='_compute_invoice_stats',
    )
    overdue_invoice_amount = fields.Float(
        string="Montant en retard",
        compute='_compute_invoice_stats',
    )
    active_opportunity_count = fields.Integer(
        string="Opportunités actives",
        compute='_compute_crm_stats',
    )

    # ==========================================================================
    # COMPUTED METHODS - LEVEL & TREND
    # ==========================================================================

    @api.depends('retention_score')
    def _compute_retention_level(self):
        for partner in self:
            score = partner.retention_score
            if score < 20:
                partner.retention_level = 'critical'
            elif score < 50:
                partner.retention_level = 'warning'
            elif score <= 80:
                partner.retention_level = 'stable'
            else:
                partner.retention_level = 'ambassador'

    @api.model
    def _group_expand_retention_level(self, levels, domain, order):
        """Ensure all Kanban columns are always displayed, even when empty."""
        return [key for key, val in type(self).retention_level.selection]

    @api.depends('retention_score', 'previous_retention_score')
    def _compute_retention_trend(self):
        for partner in self:
            diff = partner.retention_score - partner.previous_retention_score
            if diff > 5:
                partner.retention_trend = 'up'
            elif diff < -5:
                partner.retention_trend = 'down'
            else:
                partner.retention_trend = 'stable'

    # ==========================================================================
    # COMPUTED METHODS - STATISTICS
    # ==========================================================================

    def _compute_order_stats(self):
        """Compute order statistics: last order date, days since, 12-month count."""
        today = fields.Date.today()
        twelve_months_ago = today - timedelta(days=365)

        for partner in self:
            orders = self.env['sale.order'].sudo().search([
                ('partner_id', '=', partner.id),
                ('state', 'in', ['sale', 'done']),
            ], order='date_order desc')

            if orders:
                last_order = orders[0]
                last_date = (
                    last_order.date_order.date()
                    if last_order.date_order else False
                )
                partner.last_order_date = last_date
                partner.days_since_last_order = (
                    (today - last_date).days if last_date else 999
                )
                partner.order_count_12m = len(orders.filtered(
                    lambda o: o.date_order and o.date_order.date() >= twelve_months_ago
                ))
            else:
                partner.last_order_date = False
                partner.days_since_last_order = 999
                partner.order_count_12m = 0

    def _compute_invoice_stats(self):
        """Compute invoice statistics: total revenue, overdue count & amount."""
        today = fields.Date.today()

        for partner in self:
            # Total revenue from posted invoices
            posted_invoices = self.env['account.move'].sudo().search([
                ('partner_id', '=', partner.id),
                ('move_type', '=', 'out_invoice'),
                ('state', '=', 'posted'),
            ])
            partner.total_revenue = sum(
                posted_invoices.mapped('amount_total_signed')
            )

            # Overdue invoices
            overdue = self.env['account.move'].sudo().search([
                ('partner_id', '=', partner.id),
                ('move_type', '=', 'out_invoice'),
                ('payment_state', 'in', ['not_paid', 'partial']),
                ('invoice_date_due', '<', today),
                ('state', '=', 'posted'),
            ])
            partner.overdue_invoice_count = len(overdue)
            partner.overdue_invoice_amount = sum(
                overdue.mapped('amount_residual_signed')
            )

    def _compute_crm_stats(self):
        """Compute CRM statistics: active opportunities count."""
        for partner in self:
            partner.active_opportunity_count = (
                self.env['crm.lead'].sudo().search_count([
                    ('partner_id', '=', partner.id),
                    ('active', '=', True),
                    ('stage_id.is_won', '=', False),
                ])
            )

    # ==========================================================================
    # CORE LOGIC - SCORE CALCULATION
    # ==========================================================================

    def _calculate_retention_score(self):
        """
        Calculate the retention score for a partner based on behavioral data.

        Score breakdown:
        - Order frequency:   +/- 30 points max
        - Payment behavior:  +/- 30 points max
        - CRM activity:      +/- 15 points max
        - Revenue:           +10 points max
        Base score: 50

        Returns an integer between 0 and 100.
        """
        self.ensure_one()
        today = fields.Date.today()
        score = 50  # Base score

        # ==== 1. ORDER FREQUENCY (max impact: +/- 30 points) ====
        last_order = self.env['sale.order'].sudo().search([
            ('partner_id', '=', self.id),
            ('state', 'in', ['sale', 'done']),
        ], order='date_order desc', limit=1)

        if last_order and last_order.date_order:
            days = (today - last_order.date_order.date()).days
            if days <= 30:
                score += 20   # Très actif
            elif days <= 60:
                score += 10   # Actif
            elif days <= 90:
                score += 3    # Moyennement actif
            elif days <= 180:
                score -= 10   # Refroidissement
            else:
                score -= 20   # Très froid
        else:
            score -= 15       # Aucune commande

        # Bonus de fréquence (12 derniers mois)
        twelve_months_ago = today - timedelta(days=365)
        order_count = self.env['sale.order'].sudo().search_count([
            ('partner_id', '=', self.id),
            ('state', 'in', ['sale', 'done']),
            ('date_order', '>=', twelve_months_ago),
        ])
        if order_count >= 12:
            score += 10   # Acheteur mensuel
        elif order_count >= 6:
            score += 5    # Acheteur régulier
        elif order_count >= 2:
            score += 2    # Acheteur occasionnel

        # ==== 2. PAYMENT BEHAVIOR (max impact: +/- 30 points) ====
        overdue_invoices = self.env['account.move'].sudo().search([
            ('partner_id', '=', self.id),
            ('move_type', '=', 'out_invoice'),
            ('payment_state', 'in', ['not_paid', 'partial']),
            ('invoice_date_due', '<', today),
            ('state', '=', 'posted'),
        ])

        if overdue_invoices:
            overdue_count = len(overdue_invoices)
            if overdue_count >= 3:
                score -= 25   # Problèmes de paiement sérieux
            elif overdue_count == 2:
                score -= 15   # Plusieurs retards
            else:
                score -= 10   # Un seul retard

            # Pénalité supplémentaire pour factures très anciennes
            due_dates = overdue_invoices.mapped('invoice_date_due')
            if due_dates:
                oldest_due = min(due_dates)
                overdue_days = (today - oldest_due).days
                if overdue_days > 90:
                    score -= 5    # Dette très ancienne
        else:
            # Récompenser les bons payeurs
            paid_count = self.env['account.move'].sudo().search_count([
                ('partner_id', '=', self.id),
                ('move_type', '=', 'out_invoice'),
                ('payment_state', '=', 'paid'),
                ('state', '=', 'posted'),
            ])
            if paid_count >= 5:
                score += 15   # Excellent payeur
            elif paid_count >= 1:
                score += 10   # Bon payeur

        # ==== 3. CRM ACTIVITY (max impact: +15 points) ====
        active_opps = self.env['crm.lead'].sudo().search_count([
            ('partner_id', '=', self.id),
            ('active', '=', True),
            ('stage_id.is_won', '=', False),
        ])
        won_opps = self.env['crm.lead'].sudo().search_count([
            ('partner_id', '=', self.id),
            ('stage_id.is_won', '=', True),
        ])
        if active_opps > 0:
            score += 10   # Engagement actif
        if won_opps >= 3:
            score += 5    # Bon historique de conversion

        # ==== 4. REVENUE CONTRIBUTION (max impact: +10 points) ====
        total_invoiced = sum(self.env['account.move'].sudo().search([
            ('partner_id', '=', self.id),
            ('move_type', '=', 'out_invoice'),
            ('state', '=', 'posted'),
        ]).mapped('amount_total_signed'))

        if total_invoiced > 50000:
            score += 10   # Client VIP
        elif total_invoiced > 20000:
            score += 7
        elif total_invoiced > 10000:
            score += 5
        elif total_invoiced > 5000:
            score += 3

        # Clamp between 0 and 100
        return max(0, min(100, score))

    # ==========================================================================
    # USER ACTIONS
    # ==========================================================================

    def action_compute_retention_score(self):
        """Manual button: Recalculate retention score for selected partners."""
        for partner in self:
            partner.previous_retention_score = partner.retention_score
            partner.retention_score = partner._calculate_retention_score()
            partner.last_score_update = fields.Datetime.now()

        # Check if alerts/activities need to be created
        self._check_retention_alerts()
        return True

    def _check_retention_alerts(self):
        """Create activities when a partner's score drops below the threshold."""
        for partner in self:
            if (partner.retention_score < 40
                    and partner.previous_retention_score >= 40):
                partner._create_retention_activity()

    def _create_retention_activity(self):
        """Create a 'Courtesy Call' activity for the responsible salesperson."""
        self.ensure_one()

        # Check if there's already a pending retention activity
        existing = self.env['mail.activity'].sudo().search([
            ('res_model', '=', 'res.partner'),
            ('res_id', '=', self.id),
            ('summary', 'ilike', 'rétention'),
            ('date_deadline', '>=', fields.Date.today()),
        ], limit=1)

        if existing:
            return  # Don't create duplicates

        try:
            self.activity_schedule(
                act_type_xmlid='mail.mail_activity_data_call',
                date_deadline=fields.Date.today() + timedelta(days=2),
                summary=_('🔴 Alerte Rétention - %s', self.name),
                note=_(
                    'Le score de rétention de <b>%s</b> est tombé à '
                    '<b>%s/100</b> (précédent : %s/100).<br/>'
                    '<b>Action recommandée :</b> Appel de courtoisie immédiat.',
                    self.name,
                    self.retention_score,
                    self.previous_retention_score,
                ),
                user_id=self.user_id.id or self.env.user.id,
            )
            _logger.info(
                'Retention alert activity created for partner %s (score: %s)',
                self.name, self.retention_score
            )
        except Exception as e:
            _logger.error(
                'Failed to create retention activity for %s: %s',
                self.name, str(e)
            )

    # ==========================================================================
    # CRON JOBS
    # ==========================================================================

    @api.model
    def _cron_compute_all_retention_scores(self):
        """
        Cron job (daily): Recompute retention scores for all customers.
        Also creates activities for partners whose score drops below 40.
        """
        _logger.info('[Retention] Starting daily score recomputation...')

        # Get all partners who are customers or have been scored before
        partners = self.search([
            '|',
            ('customer_rank', '>', 0),
            ('retention_score', '!=', 50),
        ])

        count = 0
        for partner in partners:
            try:
                old_score = partner.retention_score
                partner.previous_retention_score = old_score
                new_score = partner._calculate_retention_score()
                partner.retention_score = new_score
                partner.last_score_update = fields.Datetime.now()

                # Auto-create activity if score dropped below 40
                if new_score < 40 and old_score >= 40:
                    partner._create_retention_activity()

                count += 1
            except Exception as e:
                _logger.error(
                    '[Retention] Error computing score for partner %s (ID %s): %s',
                    partner.name, partner.id, str(e)
                )

        _logger.info(
            '[Retention] Score recomputation complete. %s partners updated.', count
        )

    @api.model
    def _cron_send_retention_alerts(self):
        """
        Cron job (weekly, Monday): Send email alert to sales managers
        listing all clients with a retention score below 30.
        """
        _logger.info('[Retention] Sending weekly retention alerts...')

        # Find critical partners (score < 30)
        critical_partners = self.search([
            ('retention_score', '<', 30),
            ('customer_rank', '>', 0),
        ], order='retention_score asc', limit=50)

        if not critical_partners:
            _logger.info('[Retention] No critical clients found. Skipping alert.')
            return

        # Identify sales managers to notify
        sales_mgr_group = self.env.ref(
            'sales_team.group_sale_manager', raise_if_not_found=False
        )
        if sales_mgr_group:
            managers = sales_mgr_group.users.filtered(lambda u: u.email)
        else:
            # Fallback: notify system administrators
            managers = self.env['res.users'].sudo().search([
                ('groups_id', 'in', [self.env.ref('base.group_system').id]),
            ], limit=3).filtered(lambda u: u.email)

        if not managers:
            _logger.warning('[Retention] No managers found to send alerts.')
            return

        # Build the HTML table rows
        partner_rows = ""
        for p in critical_partners:
            level_color = '#dc3545' if p.retention_score < 20 else '#fd7e14'
            trend_map = {'down': '↘', 'stable': '→', 'up': '↗'}
            trend_icon = trend_map.get(p.retention_trend, '→')

            partner_rows += (
                '<tr>'
                f'<td style="padding:8px;border-bottom:1px solid #eee;">{p.name}</td>'
                f'<td style="padding:8px;border-bottom:1px solid #eee;text-align:center;">'
                f'<span style="background-color:{level_color};color:white;padding:3px 10px;'
                f'border-radius:12px;font-weight:bold;">{p.retention_score}/100</span></td>'
                f'<td style="padding:8px;border-bottom:1px solid #eee;text-align:center;">'
                f'{trend_icon}</td>'
                f'<td style="padding:8px;border-bottom:1px solid #eee;">'
                f'{p.overdue_invoice_count} facture(s)</td>'
                f'<td style="padding:8px;border-bottom:1px solid #eee;">'
                f'{p.days_since_last_order} jours</td>'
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
                    {len(critical_partners)} client(s) avec un score inférieur à 30/100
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
                                       border-bottom:2px solid #dee2e6;">Retard Paiement</th>
                            <th style="padding:10px;text-align:left;
                                       border-bottom:2px solid #dee2e6;">Dernière Commande</th>
                        </tr>
                    </thead>
                    <tbody>{partner_rows}</tbody>
                </table>
                <div style="margin-top:20px;padding:15px;background:#fff3cd;
                            border-radius:8px;border-left:4px solid #ffc107;">
                    <strong>💡 Action recommandée :</strong>
                    Contactez ces clients dans les plus brefs délais pour comprendre
                    leurs besoins et résoudre les éventuels problèmes.
                </div>
            </div>
        </div>
        """

        subject = _(
            '🚨 Alerte Rétention - %s client(s) en danger',
            len(critical_partners),
        )

        for manager in managers:
            try:
                mail = self.env['mail.mail'].sudo().create({
                    'subject': subject,
                    'email_to': manager.email,
                    'body_html': body_html,
                    'auto_delete': True,
                })
                mail.send()
                _logger.info(
                    '[Retention] Alert email sent to %s', manager.email
                )
            except Exception as e:
                _logger.error(
                    '[Retention] Failed to send alert to %s: %s',
                    manager.email, str(e)
                )

        _logger.info('[Retention] Weekly alerts processed.')