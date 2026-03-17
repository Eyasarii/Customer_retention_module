import logging
from datetime import timedelta

from odoo import api, fields, models, _

_logger = logging.getLogger(__name__)


class RetentionAlert(models.Model):
    """
    Modèle personnalisé : retention.alert
    Table propre pour stocker les alertes de rétention.
    Liée à customer_retention.client via un Many2one.
    """
    _name = 'retention.alert'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _description = 'Alerte de Rétention Client'
    _order = 'create_date desc'
    _rec_name = 'client_id'

    # ==========================================================================
    # CHAMPS
    # ==========================================================================

    client_id = fields.Many2one(
        'customer_retention.client',
        string="Client",
        required=True,
        ondelete='cascade',
        index=True,
    )
    score_id = fields.Many2one(
        'retention.score',
        string="Score Associé",
        ondelete='set null',
    )
    alert_type = fields.Selection(
        selection=[
            ('score_drop', '📉 Chute de Score'),
            ('overdue_payment', '💳 Retard de Paiement'),
            ('inactivity', '😴 Inactivité'),
            ('critical', '🚨 Score Critique'),
        ],
        string="Type d'Alerte",
        required=True,
        default='score_drop',
    )
    severity = fields.Selection(
        selection=[
            ('low', '🟡 Faible'),
            ('medium', '🟠 Moyenne'),
            ('high', '🔴 Haute'),
        ],
        string="Sévérité",
        required=True,
        default='medium',
    )
    state = fields.Selection(
        selection=[
            ('new', '🆕 Nouvelle'),
            ('in_progress', '🔄 En cours'),
            ('resolved', '✅ Résolue'),
            ('dismissed', '❌ Ignorée'),
        ],
        string="Statut",
        default='new',
        tracking=True,
        group_expand='_group_expand_state',
    )
    current_score = fields.Integer(string="Score Actuel")
    previous_score = fields.Integer(string="Score Précédent")
    description = fields.Text(string="Description")
    action_taken = fields.Text(string="Action Entreprise")
    assigned_user_id = fields.Many2one(
        'res.users',
        string="Assigné à",
        default=lambda self: self.env.user,
        tracking=True,
    )
    deadline = fields.Date(
        string="Date Limite",
        default=lambda self: fields.Date.today() + timedelta(days=3),
    )
    resolution_date = fields.Datetime(
        string="Date de Résolution",
        readonly=True,
    )
    company_id = fields.Many2one(
        'res.company',
        string="Société",
        default=lambda self: self.env.company,
    )

    # Champs liés pour affichage rapide (via le client)
    client_phone = fields.Char(
        related='client_id.phone',
        string="Téléphone",
        readonly=True,
    )
    client_email = fields.Char(
        related='client_id.email',
        string="Email",
        readonly=True,
    )

    # ==========================================================================
    # GROUP EXPAND
    # ==========================================================================

    @api.model
    def _group_expand_state(self, states, domain, order):
        """Assure que toutes les colonnes Kanban sont visibles."""
        return [key for key, val in type(self).state.selection]

    # ==========================================================================
    # ACTIONS
    # ==========================================================================

    def action_mark_in_progress(self):
        """Marquer l'alerte comme en cours de traitement."""
        self.write({'state': 'in_progress'})

    def action_mark_resolved(self):
        """Marquer l'alerte comme résolue."""
        self.write({
            'state': 'resolved',
            'resolution_date': fields.Datetime.now(),
        })

    def action_dismiss(self):
        """Ignorer l'alerte."""
        self.write({'state': 'dismissed'})

    def action_reopen(self):
        """Réouvrir l'alerte."""
        self.write({
            'state': 'new',
            'resolution_date': False,
        })

    # ==========================================================================
    # MÉTHODE DE CRÉATION D'ALERTE (appelée par le cron)
    # ==========================================================================

    @api.model
    def _create_alert(self, client, new_score, old_score):
        """Crée une alerte quand le score d'un client chute sous le seuil."""
        # Déterminer le type et la sévérité
        if new_score < 20:
            alert_type = 'critical'
            severity = 'high'
        elif old_score >= 40 and new_score < 40:
            alert_type = 'score_drop'
            severity = 'high'
        else:
            alert_type = 'score_drop'
            severity = 'medium'

        # Vérifier qu'il n'y a pas déjà une alerte active pour ce client
        existing = self.sudo().search([
            ('client_id', '=', client.id),
            ('state', 'in', ['new', 'in_progress']),
        ], limit=1)

        if existing:
            # Mettre à jour l'alerte existante
            existing.write({
                'current_score': new_score,
                'previous_score': old_score,
                'description': _(
                    'Le score de %s a chuté de %s à %s/100.',
                    client.name, old_score, new_score
                ),
            })
            return existing

        # Créer une nouvelle alerte
        alert = self.sudo().create({
            'client_id': client.id,
            'alert_type': alert_type,
            'severity': severity,
            'current_score': new_score,
            'previous_score': old_score,
            'assigned_user_id': self.env.user.id,
            'description': _(
                'Le score de rétention de %s est passé de %s à %s/100.\n'
                'Action recommandée : Appel de courtoisie dans les 48 heures.',
                client.name, old_score, new_score
            ),
        })

        _logger.info(
            '[Retention] Alerte créée pour %s (score: %s → %s)',
            client.name, old_score, new_score
        )
        return alert
