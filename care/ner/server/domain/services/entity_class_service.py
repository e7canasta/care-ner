"""
Entity Class Service - Domain service for entity class management.

Handles business logic that spans multiple entity classes:
- Uniqueness validation
- State transition validation
- Collection operations
"""

from typing import Optional

from ..value_objects import EntityClass, EntityState
from ..exceptions import BusinessRuleViolation, ValidationError, DuplicateResource


class EntityClassService:
    """
    Domain service for entity class operations.
    
    Validates business rules across entity class collections.
    """
    
    @staticmethod
    def validate_uniqueness(entity_classes: list[EntityClass]) -> None:
        """
        Ensure no duplicate codes in entity class list.
        
        Args:
            entity_classes: List of entity classes to validate
            
        Raises:
            DuplicateResource: If duplicate codes found
        """
        codes = [ec.code for ec in entity_classes]
        seen = set()
        duplicates = []
        
        for code in codes:
            if code in seen:
                duplicates.append(code)
            seen.add(code)
        
        if duplicates:
            raise DuplicateResource(
                "EntityClass",
                f"Duplicate codes: {', '.join(duplicates)}"
            )
    
    @staticmethod
    def find_by_code(
        entity_classes: list[EntityClass], 
        code: str
    ) -> Optional[EntityClass]:
        """
        Find entity class by code.
        
        Args:
            entity_classes: List to search
            code: Code to find
            
        Returns:
            EntityClass if found, None otherwise
        """
        for ec in entity_classes:
            if ec.code == code:
                return ec
        return None
    
    @staticmethod
    def validate_label_exists(
        entity_classes: list[EntityClass],
        label: str,
        active_only: bool = True
    ) -> bool:
        """
        Check if a label exists in the entity classes.
        
        Args:
            entity_classes: List to search
            label: Label to validate
            active_only: If True, only check active entity classes
            
        Returns:
            True if label exists
        """
        for ec in entity_classes:
            if active_only and ec.state != EntityState.ACTIVE:
                continue
            if ec.code == label:  # Labels in annotations use the code
                return True
        return False
    
    @staticmethod
    def get_active_codes(entity_classes: list[EntityClass]) -> set[str]:
        """
        Get set of active entity class codes.
        
        Args:
            entity_classes: List of entity classes
            
        Returns:
            Set of active codes
        """
        return {
            ec.code for ec in entity_classes 
            if ec.state == EntityState.ACTIVE
        }
    
    @staticmethod
    def can_add_entity_class(
        existing: list[EntityClass],
        new_class: EntityClass
    ) -> None:
        """
        Validate that a new entity class can be added.
        
        Args:
            existing: Existing entity classes
            new_class: Entity class to add
            
        Raises:
            DuplicateResource: If code already exists
        """
        for ec in existing:
            if ec.code == new_class.code:
                raise DuplicateResource(
                    "EntityClass",
                    f"Code '{new_class.code}' already exists"
                )
    
    @staticmethod
    def deprecate_by_code(
        entity_classes: list[EntityClass],
        code: str
    ) -> list[EntityClass]:
        """
        Create new list with specified entity class deprecated.
        
        Args:
            entity_classes: Original list
            code: Code to deprecate
            
        Returns:
            New list with deprecated entity class
            
        Raises:
            ValidationError: If code not found
        """
        result = []
        found = False
        
        for ec in entity_classes:
            if ec.code == code:
                result.append(ec.deprecate())
                found = True
            else:
                result.append(ec)
        
        if not found:
            raise ValidationError(
                f"Entity class not found: {code}",
                field="code",
                value=code
            )
        
        return result
    
    @staticmethod
    def validate_annotations_labels(
        entity_classes: list[EntityClass],
        labels: set[str]
    ) -> list[str]:
        """
        Validate that all annotation labels exist in entity classes.
        
        Args:
            entity_classes: Project entity classes
            labels: Labels used in annotations
            
        Returns:
            List of invalid labels (empty if all valid)
        """
        valid_codes = {ec.code for ec in entity_classes}
        invalid = [label for label in labels if label not in valid_codes]
        return invalid
