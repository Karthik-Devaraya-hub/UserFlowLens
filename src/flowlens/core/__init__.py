"""Core domain — FlowGraph aggregate, entities, value objects, enums, and ports.

This is the inner hexagon. It has ZERO external dependencies.
All other domains depend on core; core depends on nothing.

Domain Interaction Rule: core/ is imported by all domains but imports from none.
"""
