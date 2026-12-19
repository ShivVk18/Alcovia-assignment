class AuthorizationService:
    def __init__(self,data_service):
        self.data_service = data_service
        


    def can_access_student(self,caller_id,role,student_id):
        if role == "teen":
            return caller_id == student_id
        elif role == "parent":
            parent = next(
                (p for p in self.data_service.parents if p["parent_id"] == caller_id),None
            )
            
            if parent is None:
                return False
            
            
            return student_id in parent["student_ids"]
        
        elif role == "coach":
            coach = next(
                (c for c in self.data_service.coaches if c["coach_id"] == caller_id),None
            )
            
            if coach is None:
                return False
            
            
            return student_id in coach["student_ids"]
        
        
        return False

    def get_accessible_student_ids(self,caller_id,role):
        """Student ids the caller may access, or None if the caller does not exist."""
        if role == "teen":
            exists = any(s["student_id"] == caller_id for s in self.data_service.students)
            return [caller_id] if exists else None

        if role == "parent":
            people, id_field = self.data_service.parents, "parent_id"
        else:
            people, id_field = self.data_service.coaches, "coach_id"

        person = next((p for p in people if p[id_field] == caller_id), None)
        return person["student_ids"] if person else None
