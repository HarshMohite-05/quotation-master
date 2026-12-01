"""Additive Plant-only storage, created when a Plant draft is saved."""
from sqlalchemy import MetaData, Table, Column, Integer, Text, ForeignKey
from database.tables import quotations

metadata = MetaData()
pe_quotations = Table(
    "pe_quotations", metadata,
    Column("quotation_id", Integer, ForeignKey(quotations.c.id, ondelete="CASCADE"), primary_key=True),
    Column("revision_id", Integer, nullable=False),
    Column("inputs_json", Text, nullable=False),
)
