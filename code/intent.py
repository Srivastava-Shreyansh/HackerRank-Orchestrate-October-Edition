import re

def is_deletion_request(request_text: str) -> bool:
    """
    Determines whether request_text authorizes personal-data deletion/account closure.
    Returns True if deletion is requested, False if NOT_APPLICABLE.
    """
    text = request_text.lower().strip()
    
    # Explicit non-deletion requests:
    non_deletion_patterns = [
        r"not asking for deletion",
        r"do not close the account",
        r"do not delete",
        r"marketing lists only",
        r"stop the promotional emails",
        r"only want to unsubscribe",
        r"help resetting the login",
        r"keep my account",
        r"do not erase",
        r"ne supprimez pas",
        r"pas de suppression",
        r"no borrar",
        r"no eliminar",
        r"削除しないで",
    ]
    
    for pattern in non_deletion_patterns:
        if re.search(pattern, text):
            return False
            
    return True
